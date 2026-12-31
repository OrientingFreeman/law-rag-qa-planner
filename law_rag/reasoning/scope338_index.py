"""338. Keep the secondary ranking out of inference. Recheck every proof on use."""

from .link334_index import Index as Previous
from .scope338_rank import Ranking, scores, top
from .scope338_links import Citations
from .scope338_logic import statutory
from .meaning_norm import proof
from .integrated274_proof import validate


class Index(Previous):
    def __init__(self, linked, restored, laws, graph, reverse=False):
        super().__init__(linked, restored, laws, graph, reverse)
        self.citations = Citations(self.book)
        self.experiment = Ranking(self.search, self.citations)

    def find(self, q):
        if q.day != self.book.day or not q.text.strip():
            raise ValueError("invalid request")
        if q not in self.ranks:
            self.ranks[q] = top(scores(self.search, q))
        return self.ranks[q]

    def additional(self, q):
        if q.day != self.book.day or not q.text.strip():
            raise ValueError("invalid request")
        if q.goal or q.topic or q.context or q.hold:
            return []
        hits = self.find(q)
        paths = list(statutory(q, self.book, hits))
        for units, binding in self.citations.witnesses(q, self.graph, hits):
            paths.append(
                proof(q.text, "cited_passage", True, units, request=q.key, edge=binding)
            )
        for p in paths:
            validate(q, p)
        return paths

    def match(self, q):
        return super().match(q) + self.additional(q)
