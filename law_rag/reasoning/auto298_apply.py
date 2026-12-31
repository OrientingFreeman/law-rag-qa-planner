"""297. Build the index without any queries. Resolve on complete frames only."""

from collections import Counter, defaultdict

from .auto298_frame import parse
from .auto298_scope import extract
from .auto298_graph import Graph
from .exam_live import digest
from .meaning_norm import proof
from .integrated274_proof import validate
from .transfer292_engine import Transfer


def procedural(d):
    return "형사소송법" in d["articles"] + d["summary"]


class Index:
    def __init__(self, book, *, reverse=False):
        self.book = book
        self.graph = Graph(book)
        self.index = defaultdict(list)
        self.status = Counter()
        self.candidates = {}
        for key, doc in sorted(book.tl.docs.items(), reverse=reverse):
            if not procedural(doc):
                continue
            rules = tuple(extract(key, doc))
            if not rules:
                continue
            self.candidates[key] = rules
            for r in rules:
                state, units = self.graph.review(r)
                self.index[r.frame.key].append((r, state, units))
                self.status[state] += 1
        for bucket in self.index.values():
            bucket.sort(key=lambda x: (x[0].key, x[0].start))
        self.manifest = digest(
            sorted(
                (digest(r.trace()), state, digest(units))
                for group in self.index.values()
                for r, state, units in group
            )
        )

    def prove(self, q):
        if q.day != self.book.day or not q.text.strip():
            raise ValueError("wrong cutoff or empty claim")
        if q.context or q.goal or q.topic or q.hold:
            return [], "scope"
        frame = parse(q.text)
        if not frame:
            return [], "parse"
        group = self.index.get(frame.key, ())
        if not group:
            return [], "no_frame"
        # Contrary extracted candidates, even unlicensed ones, preclude automatic reuse.
        if len({r.frame.sign for r, _, _ in group}) != 1:
            return [], "disputed"
        paths = []
        for r, state, units in group:
            if state != "accepted":
                continue
            if digest(self.book.tl.docs[r.key]) != units[0]["document"]:
                raise ValueError("changed source after registration")
            p = proof(
                q.text,
                "auto_holding",
                frame.sign == r.frame.sign,
                units,
                request=q.key,
                operator=frame.effect,
                strict_key=digest(frame.key),
                claim_sign=frame.sign,
                authority_sign=r.frame.sign,
            )
            validate(q, p)
            paths.append(p)
        return paths, "proved" if paths else "review"


class Automatic(Transfer):
    def __init__(self, index, excluded=()):
        super().__init__(index.book, excluded)
        self.registry = index

    def search(self, q):
        # Transfer masks legacy operators first. Independent new paths go
        # through the same conflict, veto and proof gates as the legacy ones.
        old, log = super().search(q)
        paths, why = self.registry.prove(q)
        return [*old, *paths], dict(log, automatic=why, automatic_paths=len(paths))
