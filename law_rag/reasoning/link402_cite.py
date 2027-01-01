"""398. Bind individual numbered items, including coordinated references."""

import re
from .cite310_text import NAMES
from .exam_live import digest
from .ratio396_laws import stable, operative

NAMES = {
    **NAMES,
    "헌법": "constitution",
    "대한민국헌법": "constitution",
    "법원조직법": "courts",
    "군법회의법": "military",
    "공직선거법": "election",
    "공직선거및선거부정방지법": "election_old",
}
ENTRY = re.compile(
    r"(?P<law>" + "|".join(sorted(NAMES, key=len, reverse=True)) + r"|같은법|동법)?"
    r"(?:제(?P<art>[1-9]\d*)조(?:의(?P<sub>[1-9]\d*))?)?"
    r"(?:제(?P<para>[1-9]\d*)항)?(?:제(?P<item>[1-9]\d*)호)?"
)
MARK = re.compile(r"(?<!\S)(\d{1,3})\.\s+")


def parse(raw):
    s = re.sub(r"[\s「」]", "", raw).removesuffix("/")
    refs = []
    law = art = para = None
    for piece in re.split(",|및|ㆍ", s):
        m = ENTRY.fullmatch(piece)
        if not m or not any(m[x] for x in ("art", "para", "item")):
            return ()
        if m["law"]:
            if m["law"] in ("같은법", "동법"):
                if len({r[0] for r in refs}) != 1:
                    return ()
            else:
                law = NAMES[m["law"]]
            art = para = None
        if m["art"]:
            art = m["art"] + ("-" + m["sub"] if m["sub"] else "")
            para = None
        if m["para"]:
            para = m["para"]
        if not law or not art:
            return ()
        refs.append((law, art, para, m["item"]))
    return tuple(refs)


def select(text, number):
    marks = list(MARK.finditer(text))
    if not marks or [m[1] for m in marks] != [str(i + 1) for i in range(len(marks))]:
        return
    header = text[: marks[0].start()].strip()
    if not header.endswith(".") or "다음" not in header:
        return
    found = None
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[m.end() : end].strip()
        # Do not lose an unnumbered qualification or an embedded sub-list.
        if not body or re.search(
            r"다만|(?:^|\s)[가나다라마바사아자차카타파하]\.\s|제\d+호|각호|[①-⑳]|\d+\.",
            body,
        ):
            return
        if m[1] == number:
            found = (header, body, m.start(), end)
    return found


def item_history(index, ref, since):
    family, article, para, item = ref
    key = article + "." + (para or "0")
    chain = [v for v in index.laws.get(family, ()) if v.day <= index.book.day]
    start = max((v.day for v in chain if v.day <= since), default=None)
    if not start or since > index.book.day:
        return
    rows = []
    for v in sorted(
        (v for v in chain if v.day >= start), key=lambda v: (v.day, v.source)
    ):
        r = v.rows.get(key)
        if (
            v.law != family
            or v.partial
            or not r
            or not r.get("items")
            or r.get("transition")
            or r.get("caution")
        ):
            return
        raw = r["text"]
        match = select(raw, item)
        if not match:
            return
        header, body, a, b = match
        scope = (operative(header), operative(body))
        if not all(scope):
            return
        rows.append((v.day, v.source, digest(raw), digest(scope), a, b))
    if len({r[3] for r in rows}) != 1:
        return
    day, source, checksum, scope, a, b = rows[-1]
    if family == "cpa":
        current = index.book.current["rows"].get("cpa." + key)
        if not current or digest(current["text"]) != checksum:
            return
    return [
        dict(
            id=family + "." + key + ":" + item,
            day=day,
            source=source,
            hash=checksum,
            scope=scope,
            span=[a, b],
            history=digest(rows),
            since=since,
        )
    ]


def verify(index, raw, since, constitution):
    refs = parse(raw)
    if not refs:
        return "unsupported_reference", ()
    out = {}
    for ref in refs:
        family, _, _, item = ref
        if family == "constitution":
            found = constitution(ref, since, index.book.day)
        elif family not in index.laws:
            return "absent_law", ()
        elif item:
            found = item_history(index, ref, since)
        else:
            found = stable(index, ref[:3], since)
        if not found:
            return "item_or_history" if item else "continuity", ()
        for unit in found:
            out[unit["id"]] = unit
    return "verified", tuple(out[k] for k in sorted(out))
