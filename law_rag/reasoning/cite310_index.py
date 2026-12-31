"""310. Retry provision failures without relaxing the independent proof obligations."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from .align304_apply import Aligned
from .align304_match import Alignment, trace, witness
from .align304_sections import references_for
from .cite310_bind import bind
from .cite310_history import verify_all
from .cite310_laws import application
from .exam_live import digest


@dataclass
class Review:
    p: object
    r: object
    old: str
    subset: bool
    link: object
    state: str
    units: list
    summary: bool


def review(match, library, p, r, old):
    book = match.index.book
    doc = book.tl.docs[r.key]
    v = match.views[r.key]
    _, ev = witness(p, v)
    subset = (
        old == "references"
        and v.layout.state == "missing"
        and bool(doc["articles"].strip())
        and not references_for(doc["articles"], 0)
    )
    link = bind(doc, v, r, ev)
    result = Review(p, r, old, subset, link, link.state, [], bool(ev))
    if link.state != "linked":
        return result
    if not ev and v.layout.state != "missing":
        result.state = "summary"
        return result
    relations = application(link, doc["body"][r.start : r.end])
    if not relations:
        result.state = "precedence"
        return result
    result.state, laws = verify_all(link, library, r.day, book.day)
    if not laws:
        return result
    data = ev or dict(item=0, layout="missing", summary=None)
    evidence = trace(
        r,
        p,
        match.index.graph,
        doc,
        dict(data, binding=link.trace(), application=relations),
    )
    result.units = [evidence, *laws]
    return result


def independent(book, left, right):
    if left.ref == right.ref or right.key in book.tl.neighbors[left.key]:
        return False
    a, b = book.tl.docs[left.key], book.tl.docs[right.key]
    return (
        a["body"] != b["body"]
        and left.ref not in b["body"]
        and right.ref not in a["body"]
    )


def certify(row, pool, book):
    if row.state != "verified":
        return row.state, []
    if row.summary:
        return "accepted", row.units
    # No summary: require the complete signed proposition and same legal scope
    # in an independent judgment. Never bootstrap a reference from its own result.
    for other in sorted(pool[row.p.key], key=lambda x: (x.r.key, x.r.start)):
        if (
            other.state == "verified"
            and other.p == row.p
            and other.link.units == row.link.units
            and independent(book, row.r, other.r)
            and row.link.source == "direct"
            and (other.summary or other.link.source == "direct")
        ):
            return "accepted", row.units + other.units
    return "no_corroboration", []


class Linked(Aligned):
    def __init__(self, source, baseline, library):
        self.book = source.book
        if baseline.book is not self.book:
            raise ValueError("inconsistent cutoff")
        self.index = defaultdict(list, {k: list(v) for k, v in baseline.index.items()})
        self.status = Counter(baseline.status)
        self.breakdown = {}
        pool = defaultdict(list)
        match = Alignment(source)
        seen = Counter()
        rows = []
        for group in source.index.values():
            for r, state, _ in group:
                p, old, _ = match.certify(r, state)
                seen[old] += 1
                if old not in ("references", "history", "missing", "accepted"):
                    continue
                row = review(match, library, p, r, old)
                rows.append(row)
                if row.state == "verified":
                    pool[p.key].append(row)
        if seen != baseline.status:
            raise ValueError("baseline denominators changed")
        stamps = []
        self.reviews = []
        for row in rows:
            if row.old == "accepted":
                continue
            state, units = certify(row, pool, self.book)
            if units:
                self.index[row.p.key].append((row.p, row.r, units))
                self.status[row.old] -= 1
                self.status["accepted"] += 1
            self.reviews.append((row, state))
            for group in [row.old] + (["unmapped"] if row.subset else []):
                counts = self.breakdown.setdefault(
                    group, dict(outcomes=Counter(), links=Counter(), history=Counter())
                )
                counts["links"][row.link.source or row.link.state] += 1
                counts["outcomes"][state] += 1
                if row.link.state == "linked":
                    counts["history"][row.state] += 1
            stamps.append(
                (digest(row.r.trace()), digest(row.link.trace()), state, digest(units))
            )
        for group in self.index.values():
            group.sort(key=lambda x: (x[1].key, x[1].start))
        self.manifest = digest([baseline.manifest, sorted(stamps)])
