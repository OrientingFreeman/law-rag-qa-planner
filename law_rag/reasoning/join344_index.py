"""343. Register signed joins beside the immutable 338 producers."""

from .scope338_index import Index as Previous
from .bridge328_index import Bridge
from .join344_search import Links
from .join344_law import statutory
from .join344_court import holdings
from .integrated274_proof import validate


class Index(Previous):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.links = Links(self)
        self.candidates = {}

    def find(self, q):
        if q.day != self.book.day or not q.text.strip():
            raise ValueError("invalid request")
        if q not in self.ranks:
            wide, linked = self.links.search(self, q)
            self.candidates[q] = (wide, linked)
            self.ranks[q] = wide[:12]
        return self.ranks[q]

    def joins(self, q):
        self.find(q)
        if q.context or q.goal or q.hold or q.topic:
            return []
        hits = self.candidates[q][1]
        paths = [*statutory(q, self, hits), *holdings(q, self, hits)]
        for p in paths:
            validate(q, p)
        return paths

    def match(self, q):
        return super().match(q) + self.joins(q)

    def compare(self, q):
        # Intermediate positive-only matching cannot classify signed conflicts.
        prior, state = Bridge.compare(self, q)
        paths = self.match(q)
        if not paths:
            return prior, state
        all_paths = prior + paths
        return all_paths, (
            "conflict" if len({p["truth"] for p in all_paths}) > 1 else "matched"
        )
