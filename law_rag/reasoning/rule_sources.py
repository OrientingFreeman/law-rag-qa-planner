"""Section, voice and holding anchors over the pinned Supreme Court texts."""

from collections import defaultdict, Counter
from datetime import datetime
import re

from .exam_doctrine import FACT, GUARD, EXCEPT
from .exam_live import digest
from .exam_modality import standard
from .exam_reason_catalog import extract, SEPARATE, SPLIT

ORDER = re.compile(r"【주\s*문】")
VOICE = re.compile(r"(다수|반대|별개|보충)\s*의견")
VOICES = {"다수": "majority", "반대": "dissent", "별개": "separate", "보충": "concurrence"}


def segments(row, doc):
    """The offsets of these diagnostic spans index the original, unnormalized 전문."""
    raw = row["전문"]
    cut = SPLIT.search(raw)
    order = ORDER.search(raw, 0, cut.start())
    if order:
        a, b = order.end(), cut.start()
        yield dict(kind="order", start=a, end=b, hash=digest(raw[a:b]))
    for span in doc["spans"]:
        a, b = span["start"], span["end"]
        text = standard(raw[a:b])
        kind = span["kind"]
        if "원심" in text or "제1심법원" in text:
            kind = "lower_reference"
        elif FACT.search(text) or "기록에" in text:
            kind = "facts"
        yield dict(
            span,
            kind=kind,
            requirement=bool(GUARD.search(text)),
            exception=bool(EXCEPT.search(text)),
        )
    # These headings may be embedded references. Never use them for inference.
    headings = list(VOICE.finditer(raw, cut.end()))
    for i, m in enumerate(headings):
        a = m.start()
        b = headings[i + 1].start() if i + 1 < len(headings) else len(raw)
        yield dict(kind=VOICES[m[1]], start=a, end=b, hash=digest(raw[a:b]))


def locate(row, doc, cert):
    raw = row["전문"]
    reason = SPLIT.split(raw)[1]
    a, b = cert["reason"]
    i, j = cert["holding"]
    s = standard(reason)[a:b]
    f = cert["fragment"]
    if (
        doc["disputed"]
        or doc["change"]
        or SEPARATE.search(reason)
        or (doc["full"], doc["summary"], doc["issue"])
        != (cert["body"], cert["summary"], cert["title"])
        or not s
        or digest(s) != cert["located"]
        or not (s == f or f == s + "다")
        or standard(row["판결요지"])[i:j] != f
    ):
        raise ValueError("unverified court text")
    return dict(
        binding=digest(cert),
        document=doc["full"],
        reasons=[a, b],
        summary=[i, j],
        located=digest(s),
    )


def inventory(rows, cases):
    grouped = defaultdict(dict)
    for k, u in cases.items():
        grouped[u["source"]][k] = u
    counts = Counter()
    anchors = {}
    docs = {}
    for row in rows:
        src = "p" + str(row["판례정보일련번호"])
        if src not in grouped or row["법원명"] != "대법원":
            continue
        doc = extract(row)
        if not doc or src in docs:
            raise ValueError("missing or duplicate reasons")
        day = datetime.strptime(str(row["선고일자"]), "%Y%m%d").date().isoformat()
        parts = list(segments(row, doc))
        docs[src] = dict(hash=doc["full"], day=day, parts=parts)
        counts.update(p["kind"] for p in parts)
        for name in ("requirement", "exception"):
            counts[name] += sum(bool(p.get(name)) for p in parts)
        for k, u in grouped[src].items():
            if day != u["day"] or u["ref"] != row["사건번호"]:
                raise ValueError("wrong opinion")
            if u["certificate"]:
                anchors[k] = locate(row, doc, u["certificate"])
    if docs.keys() != grouped.keys():
        raise ValueError("incomplete opinion inventory")
    return dict(documents=docs, anchors=anchors, counts=dict(counts))
