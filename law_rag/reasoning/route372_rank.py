"""369. Rank intact provisions and court passages by condition and effect coverage."""

from dataclasses import replace
from heapq import nsmallest
from .route372_terms import FAMILIES, extract
from .match366_frame import surface
from .align304_sections import restore
from .bridge328_index import current


def expand(raw):
    s = surface(raw)
    extra = {
        term
        for family in FAMILIES
        if any(name in s for name in family)
        for term in family
        if term not in s
    }
    return " ".join([raw, *sorted(extra)])


def score(a, b):
    shared = a.words & b.words
    if len(shared) < 2:
        return 0
    dice = 20000 * len(shared) // (len(a.words) + len(b.words))
    # Both polarities share a modality. Never reward agreement with the claim.
    return (
        dice
        + 320 * len(a.roles & b.roles)
        + 450 * len(a.guards & b.guards)
        + 400 * len(a.effects & b.effects)
        - 180 * len(a.roles - b.roles)
        - 250 * len(a.guards - b.guards)
    )


def provisions(index):
    for k, row in index.book.current["rows"].items():
        if k.startswith("cpa."):
            yield k, row
    for family in ("rules", "jury"):
        v = current(index.laws, family, index.book.day)
        if v:
            for k, row in v.rows.items():
                yield family + "." + k, row


class Ranker:
    def __init__(self, index):
        self.index = index
        self.laws = {k: extract(row["text"]) for k, row in provisions(index)}
        self.courts = {}

    def court(self, key):
        if key not in self.courts:
            doc = self.index.book.tl.docs.get(key) or self.index.supplement.docs[key]
            if doc["day"] > self.index.book.day:
                raise ValueError("future case")
            self.courts[key] = [
                extract(t.raw)
                for s in (doc["issue"], doc["summary"])
                for t in restore(s).items
            ]
        return self.courts[key]

    def rank(self, q):
        idx = self.index
        idx.find(q)
        query = extract(q.text)
        wide, legacy = idx.candidates[q]
        extra = replace(q, text=expand(q.text))
        pool = set(
            (*wide, *legacy, *idx.search.rank(extra), *idx.supplement.rank(extra)[:8])
        )
        values = {k: score(query, f) for k, f in self.laws.items()}
        for k in pool:
            if k.startswith("p"):
                values[k] = max((score(query, f) for f in self.court(k)), default=0)

        def top(keys, n):
            return nsmallest(
                n, (k for k in keys if values[k] > 0), key=lambda k: (-values[k], k)
            )

        # Protect both kinds of authority in a 24-source budget.
        keep = set(top(self.laws, 6) + top((k for k in pool if k.startswith("p")), 6))
        keep.update(top(values.keys() - keep, 24 - len(keep)))
        return tuple((k, values[k]) for k in top(keep, 24))
