"""348. Attach each complete reading to a unique reason span before signed inference."""

from .join344_index import Index as Previous
from .span348_archive import Supplement
from .span348_rank import allocate
from .span348_forms import remedy, notice, record, purpose, definition
from .link334_statute import text
from .auto298_text import paragraphs, NEXT_LIMIT
from .auto298_graph import legislation
from .exam_precedent_sources import OPINION
from .scope338_logic import conjunction
from .exam_live import digest


def readings(index, key):
    book = index.book
    sup = index.supplement
    d = sup.docs.get(key) or book.tl.docs.get(key)
    if (
        not d
        or d["day"] > book.day
        or key in book.alerts
        or d["ref"] in sup.held
        or d["ref"] in book.tl.held
        or OPINION.search(d["summary"] + d["issue"])
    ):
        return
    if key not in sup.docs and "전문증거" not in text(d["summary"]):
        return
    ps = paragraphs(d)
    for i, p in enumerate(ps):
        if i + 1 < len(ps) and NEXT_LIMIT.search(ps[i + 1].text):
            continue
        span = d["body"][p.start : p.end]
        raw = text(span)
        if p.kind == "principle":
            if key in sup.docs and not d["summary"].strip():
                args = raw, text(d["issue"]), text(d["articles"])
                reading = remedy(*args) or notice(*args) or record(*args)
            else:
                reading = purpose(raw, d)
        elif p.kind == "application" and sup.status(key) == "application":
            reading = definition(raw, d, book)
        else:
            continue
        if not reading:
            continue
        if digest(span) != p.fingerprint:
            raise ValueError("unbound passage")
        laws = (
            legislation(book, reading.references, d["day"])
            if reading.references
            else []
        )
        if reading.references and not laws:
            continue
        if any(book.current["rows"][u["id"]].get("transition") for u in laws):
            continue
        unit = dict(
            id=key,
            day=d["day"],
            ref=d["ref"],
            hash=p.fingerprint,
            span=[p.start, p.end],
            document=digest(d),
            issue=digest(d["issue"]),
            summary=digest(d["summary"]),
        )
        yield reading, [unit, *laws]


class Index(Previous):
    def __init__(self, *args, applications, **kwargs):
        super().__init__(*args, **kwargs)
        self.supplement = Supplement(
            self.book, applications, kwargs.get("reverse", False)
        )
        self.baseline = {}

    def find(self, q):
        if q.day != self.book.day or not q.text.strip():
            raise ValueError("invalid request")
        if q not in self.ranks:
            wide, linked, mixed = allocate(self, q)
            self.candidates[q] = (wide, mixed)
            self.baseline[q] = linked
            self.ranks[q] = wide[:12]
        return self.ranks[q]

    def evidence(self, q):
        self.find(q)
        if q.hold or q.goal or q.topic or q.context:
            return
        claim = text(q.text).replace("「형사소송법」", "형사소송법")
        if not any(
            term in claim for term in ("치유", "송달", "증명력", "요증사실", "의‘")
        ):
            return
        for key in self.candidates[q][1]:
            if not key.startswith("p"):
                continue
            found = [
                (r, u) for r, u in readings(self, key) if r.sign(claim) is not None
            ]
            if len(found) != 1:
                continue
            r, units = found[0]
            parts = [(s, True, units) for s in r.premises] + [
                ("claimed_effect", r.sign(claim), units)
            ]
            path = conjunction(q, r.method, parts)
            if path:
                yield path, r

    def match(self, q):
        return super().match(q) + [p for p, _ in self.evidence(q)]
