"""461. Check original reasons, reviewed limits and source history for every leaf."""

import re
from .proof462_forms import surface, compare, terminal
from .proof462_burden import burden
from .proof462_corroboration import corroboration
from .proof462_history import references
from .match366_frame import digest
from .route372_scope import statute
from .syntax322_index import usable
from .ratio396_read import contested
from .ratio396_spans import numbered
from .scope450_reasons import passage
from .auto298_text import paragraphs
from .align304_sections import restore, Item

NO = ("different_issue", None, ())
BLOCK = ("restriction", None, ())


def read(raw):
    return burden(raw) or corroboration(raw) or terminal(raw)


# Court record, issue number, paragraph of reasons, cues shared by summary
# and actual reasons, and a fingerprint covering qualifications outside them.
SOURCES = {
    "public_interest": (
        "95도1473",
        1,
        2,
        ("행위자가증명", "엄격한증거에의하여야하는것은아니", "제310조의2"),
        "b5a202463708b1e14cafabda1f99f48eeb7d23d6db99940d5c6f966c7fb24a5f",
    ),
    "formula_inputs": (
        "2000도3307",
        2,
        6,
        ("위드마크", "음주시각", "체중", "엄격한증명"),
        "6cf29be68d1b8a95f79d4778ec728fd294d3bbc579223a1ebda46d8d916961ac",
    ),
    "trust": (
        "2000도1743",
        1,
        4,
        ("특신상태", "검사가그존재", "자유로운증명"),
        "6dfa5c5d2d6b3129860faa734de41ba4cd7afb8dfd77a98befda9ca02632ee54",
    ),
    "charge": (
        "97도974",
        3,
        21,
        ("공소사실에대한거증책임은검사에게", "합리적인의심"),
        "32d9c8bfd858c8379981c48a2d21fa5f670cafc973f8eac2b386fe202b373cde",
    ),
    "forfeiture": (
        "91도3346",
        2,
        4,
        ("추징액의인정", "엄격한증명을필요로하지"),
        "c53f6c24ee8ccdfc48c6d1dbb771e1a2d429ef8f26ccb60e3e4a620f847f906f",
    ),
    "motive_only": (
        "90도2010",
        0,
        0,
        ("객관적부분", "관련이없는범행의침입동기", "보강증거가될수없다"),
        "7be37ea803b52397777426cedf325f014f088f93e805f1ce4c97bdb247c6b712",
    ),
    "observed_absence": (
        "83도686",
        0,
        2,
        ("남편", "간통범행일시경", "가출과외박이잦아", "보강증거가될수있다"),
        "77ed29997288029d5441c0cb935a0753dab9bdb435272cf6f30bed2503ae124e",
    ),
    "property_trace": (
        "85도1838",
        2,
        3,
        (
            "반지1개",
            "매입",
            "편취물품의소재내지행방",
            "형식적으로",
            "보강하는증거가될수있다",
        ),
        "e409969fdf7725d60ecf1c3a82c3076db8a2ba381f1f87a4c25472993158efb4",
    ),
}


def conclusion(x, note, reason):
    if x.action == "possible_support":
        yes = (
            "보강증거가될수있다"
            if x.subject == "observed_absence"
            else "보강하는증거가될수있다"
        )
        if all("보강증거가될수없다" in s for s in (note, reason)):
            return "no"
        if all(yes in s for s in (note, reason)):
            return "yes"
    if x.action == "standard":
        if x.subject == "formula_inputs":
            return "엄격한"
        if x.subject in ("public_interest", "trust", "forfeiture"):
            return "자유로운"
    if x.action == "bearer":
        if x.subject == "public_interest":
            return "행위자"
        if x.subject in ("charge", "trust"):
            return "검사"


def reviewed(idx, h, d, x):
    if x.subject == "authorship" and d["ref"] == "2000도1743":
        return "distinct_requirement", None, ()
    spec = SOURCES.get(x.subject)
    if not spec or d["ref"] != spec[0] or h.number != spec[1]:
        return NO
    _, number, position, cues, fingerprint = spec
    if digest(d) != fingerprint:
        return BLOCK
    fields = {}
    for key in ("issue", "summary", "articles"):
        n = 0 if key == "articles" and x.subject == "property_trace" else number
        field = next((p for p in restore(d[key]).items if p.number == n), None)
        # Later joint labels prevent a global numbering. Only use the
        # delimited second citation of this already pinned court record.
        if not field and key == "articles" and x.subject == "forfeiture":
            m = re.search(
                r"나[.]\s*(형법\s*제48조,\s*형사소송법\s*제307조)\s*/\s*다[.]", d[key]
            )
            if m:
                field = Item(n, m.start(1), m.end(1), m[1])
        if not field:
            return "sections_missing", None, ()
        fields[key] = field
    if h.lane not in ("issue", "summary") or digest(fields[h.lane].raw) != h.stamp:
        raise ValueError("changed holding")
    ps = paragraphs(d)
    if position >= len(ps):
        return BLOCK

    def span(i):
        p = ps[i]
        raw = d["body"][p.start : p.end]
        if digest(raw) != p.fingerprint:
            raise ValueError("changed paragraph")
        return raw, dict(span=[p.start, p.end], hash=p.fingerprint)

    raw, unit = span(position)
    reason = surface(raw)
    note = surface(fields["summary"].raw)
    if not all(t in reason and t in note for t in cues):
        return BLOCK
    if x.subject == "property_trace":
        # Possibility only. Preserve the Court's warning on incompatible goods.
        limit, restriction = span(5)
        if "저촉되는내용" not in surface(
            limit
        ) or "보강증거가될수없을것이다" not in surface(limit):
            return BLOCK
        unit["incompatible_goods"] = restriction
    expected = conclusion(x, note, reason)
    if not expected:
        return "unallocated", None, ()
    status, refs = references(idx, x.subject, fields["articles"].raw, d["day"])
    if not refs:
        return status, None, ()
    value = x.value
    if x.subject == "public_interest" and value == "피고인":
        value = "행위자"
    unit.update(
        id=h.key,
        ref=d["ref"],
        day=d["day"],
        document=fingerprint,
        sections={k: p.stamp for k, p in fields.items()},
        subject=x.subject,
        action=x.action,
        holding=expected,
    )
    return x.subject, value == expected, (unit, *refs)


def check(idx, h, x, scoped):
    if h.lane == "law":
        if x.action in ("standard", "bearer", "possible_support"):
            return NO
        pair = statute(idx, h.key)
        if not pair or not usable(pair[0]):
            return NO
        raw = pair[0]["text"]
        if digest(raw) != h.stamp:
            raise ValueError("changed statute")
        f = terminal(raw)
        if not f:
            return NO
        method, sign = compare(x, f.effects[0])
        return method, sign, (pair[1],) if sign is not None else ()
    d = idx.book.tl.docs.get(h.key)
    if not d or contested(d, idx, h.key):
        return "review", None, ()
    if x.action in ("standard", "bearer", "possible_support"):
        return reviewed(idx, h, d, x) if scoped else NO
    fields = numbered(d, h)
    if not fields or not fields["summary"]:
        return "sections_missing", None, ()
    note = surface(fields["summary"].raw)
    f = terminal(note)
    if not f or re.search("사례|한정|예외|적극|소극", fields["issue"].raw):
        return NO
    method, sign = compare(x, f.effects[0])
    if sign is None:
        return method, None, ()
    u = passage(h, d, fields, x.action, lambda s: s == note)
    if not u:
        return BLOCK
    status, refs = references(idx, "terminal", fields["articles"].raw, d["day"])
    if not refs:
        return status, None, ()
    return method, sign, (u, *refs)
