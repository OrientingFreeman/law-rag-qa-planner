"""323. Restore alternate effective dates, same-day versions and addendum warnings."""

from dataclasses import asdict
from datetime import date
import re
from .exam_sources import Page, MAX_BYTES
from .exam_live import digest
from .cite310_laws import Edition, library

LAWS = {
    "001692": ("형법", "criminal"),
    "005988": ("형사소송규칙", "rules"),
    "010458": ("국민의 형사재판 참여에 관한 법률", "jury"),
}
HEADER = re.compile(r"제(\d+)조(?:의(\d+))?\s*(?:\([^()]*\))?\s*(.*)")
ARTICLE = re.compile(r"제(\d+)조(?:의(\d+))?")
NOTICE = re.compile(r"적용례|경과조치|시행전|종전의|효력정지|적용에관한")


def decode(raw, law, source, day):
    if not raw or len(raw) > MAX_BYTES or law not in LAWS:
        raise ValueError("invalid snapshot")
    p = Page()
    p.feed(raw.decode("utf-8"))
    p.close()
    name, family = LAWS[law]
    meta = {
        "lsNm": name,
        "lsId": law,
        "lsiSeq": source,
        "efYd": date.fromisoformat(day).strftime("%Y%m%d"),
    }
    if any(p.meta.get(k) != v for k, v in meta.items()):
        raise ValueError("wrong statute, date or version")
    rows = {}
    notes = []
    article = None
    for kind, _, text in p.rows:
        if kind.startswith("pty3"):
            notes.append(text)
            continue
        if kind == "pty1_p4":
            m = HEADER.fullmatch(text)
            if not m:
                raise ValueError("bad article header")
            article = m[1] + ("-" + m[2] if m[2] else "")
            caution = f"Y{int(m[1]):04d}{int(m[2] or 0):02d}" in p.cautions
            text = m[3].strip()
        elif kind == "pty1_de2h" and article:
            rows[k]["text"] += " " + text
            rows[k]["items"] = True
            continue
        elif kind != "pty1_de2_1":
            continue
        if not article:
            raise ValueError("orphan paragraph")
        paragraph = 0
        if text and "①" <= text[0] <= "⑳":
            paragraph = ord(text[0]) - ord("①") + 1
            text = text[1:].strip()
        k = f"{article}.{paragraph}"
        if k in rows:
            raise ValueError("duplicate paragraph " + k)
        rows[k] = dict(text=text, caution=caution, items=False)
    if not rows:
        raise ValueError("empty law")
    # Do not mistake the addendum's own article number for a body reference.
    flagged = set()
    unresolved = []
    for text in notes:
        s = re.sub(r"^제\d+조(?:의\d+)?", "", re.sub(r"\s+", "", text))
        if not NOTICE.search(s):
            continue
        refs = {a + ("-" + b if b else "") for a, b in ARTICLE.findall(s)}
        if not refs:
            unresolved.append(digest(text))
        flagged.update(refs)
    for k, row in rows.items():
        if k.split(".")[0] in flagged:
            row["transition"] = True
    version = Edition(family, day, "l" + source, rows)
    return version, dict(
        body=digest(asdict(version)),
        addenda=digest(notes),
        sections=len(notes),
        warnings=len(flagged),
        unscoped=len(unresolved),
    )


def expand(original, versions, day):
    # Keep pre-existing sources for unaffected laws. Validate any overlap before replacement.
    extra = {(v.law, v.day, v.source): v for v in versions if v.day <= day}
    for chain in original.values():
        for v in chain:
            key = (v.law, v.day, v.source)
            if key in extra:
                rows = extra[key].rows
                if any(
                    k not in rows or rows[k]["text"] != r["text"]
                    for k, r in v.rows.items()
                ):
                    raise ValueError("inconsistent prior edition")
            else:
                extra[key] = v
    return library(extra.values(), day)
