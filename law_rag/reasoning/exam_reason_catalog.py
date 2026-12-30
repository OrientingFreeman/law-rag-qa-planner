"""Located candidates from Supreme Court reasons. Extraction never creates a vote."""

from collections import Counter
from datetime import datetime
import re
from .exam_opinion_links import CUTOFF
from .exam_precedent_sources import RECORD, LOWER, INTRO, EVALUATION, OPINION, CHANGE, ENUM
from .exam_doctrine import CUT, DANGER, FACT, BACK, GUARD, EXCEPT, article_refs
from .exam_modality import standard
from .exam_live import digest

SPLIT = re.compile(r"【이\s*유】")
SEPARATE = re.compile(r"(?:반대|보충|별개)\s*의견")
FORM = re.compile(
    r"하여야|해야|할수|해서는|되지않|하지못|의미한다|따라야|해당한다|허용|인정된다|효력이|보아야|타당하다|원칙이다"
)
CASE = re.compile(
    "피고인[은이가]|사건의|사안에서|원심|이사건|판시|상고이유|재항고인|신청인[은이가]|공소사실에의하면|기록상"
)


def extract(row):
    raw = row.get("전문") or ""
    summary = row.get("판결요지") or ""
    heading = row.get("판시사항") or ""
    parts = list(SPLIT.finditer(raw))
    if len(parts) != 1:
        return None
    start = parts[0].end()
    main = SEPARATE.split(raw[start:], 1)[0]
    plenary = "전원합의체" in (row.get("판결유형") or "")
    disputed = bool(SEPARATE.search(raw) or OPINION.search(summary) or plenary)
    main_head = standard(SEPARATE.split(summary, 1)[0])
    change = bool(CHANGE.search(main))
    result = []
    for end in [m.end() + start for m in CUT.finditer(main)] + [start + len(main)]:
        a = start
        start = end
        while a < end and raw[a].isspace():
            a += 1
        if end - a < 15:
            continue
        text = raw[a:end]
        form = standard(ENUM.sub("", text))
        if RECORD.search(text) or LOWER.search(text) or FACT.search(form) or CASE.search(form):
            kind = "application"
        elif EVALUATION.search(text) or "결정한다" in form:
            kind = "conclusion"
        elif (
            not form.endswith("다")
            or INTRO.search(text)
            or DANGER.search(form)
            or BACK.search(form)
            or len(form) > 420
            or not FORM.search(form)
            or re.match(r"\s*(다만|그러나)", raw[end:])
            or any(t in form for t in ("의견", "주장", "‘", "“", "”", "’"))
        ):
            kind = "dependent"
        else:
            kind = "principle"
        # Preserve both positive and negative cases, retain adjacent context for review.
        result.append(
            dict(
                kind=kind,
                start=a,
                end=end,
                hash=digest(text),
                corroborated=len(form) >= 24 and form in main_head,
            )
        )
    return dict(
        full=digest(raw),
        issue=digest(heading),
        summary=digest(summary),
        plenary=plenary,
        disputed=disputed,
        change=change,
        spans=result,
    )


def build(rows, allowed):
    data = {}
    for row in rows:
        key = "p" + str(row["판례정보일련번호"])
        if key not in allowed or row["법원명"] != "대법원":
            continue
        day = datetime.strptime(str(row["선고일자"]), "%Y%m%d").date().isoformat()
        if [row["사건번호"], day] != list(allowed[key]) or day > CUTOFF:
            raise ValueError("unexpected authority identity")
        doc = extract(row)
        if not doc:
            continue
        if key in data:
            raise ValueError("duplicate opinion")
        raw = row["전문"]
        for span in doc["spans"]:
            if span["kind"] == "principle":
                text = raw[span["start"] : span["end"]]
                form = standard(text)
                guards = list(GUARD.finditer(form))
                split = guards[-1].end() if guards else 0
                span.update(
                    text=text,
                    condition=digest(form[:split]) if split else None,
                    negative=bool(re.search("않|없|못|아니", form[:split])),
                    effect=digest(form[split:]),
                    exception=bool(EXCEPT.search(form)),
                    laws=article_refs(text),
                )
        data[key] = dict(doc, ref=row["사건번호"], day=day)
    return data


def dated(data, allowed, day):
    docs = {}
    totals = Counter()
    for k, doc in data.items():
        if k not in allowed or doc["day"] > day:
            continue
        if list(allowed[k]) != [doc["ref"], doc["day"]]:
            raise ValueError("opinion drift")
        docs[k] = doc
        totals["documents"] += 1
        totals["disputed"] += doc["disputed"]
        totals["change_review"] += doc["change"]
        for part in doc["spans"]:
            totals[part["kind"]] += 1
            if part["kind"] == "principle":
                if digest(part["text"]) != part["hash"] or part["end"] - part["start"] != len(
                    part["text"]
                ):
                    raise ValueError("invalid reason span")
                totals["corroborated"] += part["corroborated"]
                totals["guarded"] += bool(part["condition"])
                totals["exception"] += part["exception"]
    return docs, totals
