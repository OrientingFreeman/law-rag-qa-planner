"""393. Verify every co-cited article across all available enactments and ties."""

from datetime import date
import re
from .exam_live import digest
from .cite310_text import NAMES, LAW

ENTRY = re.compile(
    rf"(?P<law>{LAW})?(?:제(?P<a>\d+)조(?:의(?P<sub>\d+))?)?(?:제(?P<n>\d+)항)?"
)
NOTE = re.compile(r"(?<=\.)<(?:개정|신설)(\d{4})[.ㆍ](\d{1,2})[.ㆍ](\d{1,2})>$")
# One legacy export lacks the last bracket of an amendment date. Bind this
# exception to its exact raw source, never to a generic incomplete suffix.
BROKEN_NOTE = "6c3903ec27439e0d8b4187d3f897f0fd9e06c02ee87581fbeaa2e5a3120d5322"


def citations(raw):
    text = re.sub(r"[\s「」]", "", raw).removesuffix("/")
    law = article = None
    out = []
    for piece in re.split(",|및|ㆍ", text):
        m = ENTRY.fullmatch(piece)
        if not m or not (m["a"] or m["n"]):
            return ()
        if m["law"]:
            law = NAMES[m["law"]]
            article = None
        if m["a"]:
            article = m["a"] + ("-" + m["sub"] if m["sub"] else "")
        if not law or not article:
            return ()
        out.append((law, article, m["n"]))
    return tuple(out)


def operative(raw):
    if digest(raw) == BROKEN_NOTE:
        raw += ">"
    s = "".join(raw.split())
    m = NOTE.search(s)
    if m:
        try:
            date(*map(int, m.groups()))
        except ValueError:
            return
        s = s[: m.start()]
    if s and not re.search("[<>]", s):
        return s


def stable(index, ref, since):
    family, article, n = ref
    day = index.book.day
    chain = [v for v in index.laws.get(family, ()) if v.law == family and v.day <= day]
    start = max((v.day for v in chain if v.day <= since), default=None)
    if not start or since > day:
        return
    chain = sorted(
        (v for v in chain if v.day >= start), key=lambda v: (v.day, v.source)
    )
    keys = None
    history = {}
    for v in chain:
        if v.partial:
            return
        present = (
            {k for k in v.rows if k.startswith(article + ".")}
            if not n
            else {article + "." + n}
        )
        if not present or (keys is not None and keys != present):
            return
        keys = present
        for key in sorted(keys):
            r = v.rows.get(key)
            if not r or r.get("transition") or r.get("caution"):
                return
            text = operative(r["text"])
            if not text:
                return
            history.setdefault(key, []).append(
                (v.day, v.source, digest(r["text"]), digest(text))
            )
    units = []
    for key, rows in history.items():
        if len({r[-1] for r in rows}) != 1:
            return
        effective, source, checksum, scope = rows[-1]
        if family == "cpa":
            active = index.book.current["rows"].get("cpa." + key)
            if not active or checksum != digest(active["text"]):
                return
        units.append(
            dict(
                id=family + "." + key,
                day=effective,
                source=source,
                hash=checksum,
                scope=scope,
                history=digest(rows),
                since=since,
            )
        )
    return units


def verify(index, raw, since):
    refs = citations(raw)
    if not refs:
        return "citation_scope", ()
    units = {}
    for ref in refs:
        found = stable(index, ref, since)
        if not found:
            return "continuity", ()
        for u in found:
            units[u["id"]] = u
    return "verified", tuple(units[k] for k in sorted(units))
