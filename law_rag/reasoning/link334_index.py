"""333. Route complete matches into existing conflict, scope and veto checks."""

from .bridge328_index import Bridge, Query, proof, validate, digest
from .link334_search import Search
from .link334_statute import render, text
from .link334_court import surface, corroborate


class Index(Bridge):
    def __init__(self, linked, restored, laws, graph, reverse=False):
        super().__init__(linked, restored, laws, reverse)
        if graph.book is not self.book:
            raise ValueError("different timelines")
        self.graph = graph
        self.search = Search(self.book, laws, reverse)
        self.manifest = digest([self.manifest, self.search.manifest])
        self.ranks = {}

    def find(self, q):
        if q.day != self.book.day or not q.text.strip():
            raise ValueError("invalid claim or date")
        if q not in self.ranks:
            self.ranks[q] = self.search.rank(q)
        return self.ranks[q]

    def match(self, q):
        if q.day != self.book.day or not q.text.strip():
            raise ValueError("invalid claim or date")
        if q.goal or q.topic or q.context or q.hold:
            return []
        hits = self.find(q)
        claim = surface(q.text)
        paths = []
        for key in hits:
            if key.startswith("cpa."):
                for phrase, kind, units, details in render(self.book, key):
                    if text(q.text) == phrase:
                        paths.append(
                            proof(
                                q.text,
                                kind,
                                True,
                                units,
                                request=q.key,
                                derivation_source=details,
                                form=digest(phrase),
                            )
                        )
            elif key in self.book.tl.docs and claim:
                units = corroborate(self.book, self.graph, key, claim)
                if units:
                    paths.append(
                        proof(
                            q.text,
                            "paired_passage",
                            True,
                            units,
                            request=q.key,
                            form=digest(claim),
                        )
                    )
        for p in paths:
            validate(q, p)
        return paths

    def compare(self, q):
        old, state = super().compare(q)
        paths = self.match(q)
        if not paths:
            return old, state
        return old + paths, (
            "conflict" if any(not p["truth"] for p in old) else "matched"
        )


def controls(idx, q, paths):
    """A perturbation cannot keep its old license. Other proofs may still exist."""
    if not paths:
        return []
    original = {digest(p["trace"]) for p in paths}
    cases = [
        ("exception", Query("다만, " + q.text, q.day)),
        ("context", Query(q.text, q.day, context="별도 사실")),
        (
            "other_action",
            Query(q.text.rstrip().removesuffix(".") + "고 주장한다.", q.day),
        ),
    ]
    results = []
    for label, case in cases:
        if any(digest(p["trace"]) in original for p in idx.match(case)):
            raise ValueError("unsafe reuse: " + label)
        results.append((label, case.key))
    return results
