"""260. Typed legal evidence edges, isolated by cutoff and by use."""

from collections import Counter, defaultdict
from dataclasses import asdict, replace
from .exam_live import digest
from .ground262_cases import constitutional, supreme
from .ground262_statutes import provisions
from .ground262_notes import annotate

# Selected continuity checks on the procedural mechanisms used in the reasons.
# The basis of a right is an interpretation, not a challenged article's disposition.
SUPPORT = {
    "primary": (("254.4", "공소사실"), ("161-2.1", "신문"), ("310-2.0", "증거")),
    "witness": (("146.0", "증인으로신문"), ("161-2.1", "신문")),
    "basis": (),
}
CITES = {
    "primary": ("제254조제4항", "제161조의2", "제310조의2"),
    "witness": ("제161조의2",),
    "basis": ("제27조제3항",),
}


def link(book, doc, rule):
    (ref,) = rule.authority
    if ref["document"] != digest(doc) or ref["day"] > book.day:
        raise ValueError("detached authority")
    if not all(k in doc["reasons"] for k in CITES[rule.kind]):
        return
    links = tuple(book.law(k, p, since=ref["day"]) for k, p in SUPPORT[rule.kind])
    if all(links):
        return replace(rule, authority=(ref, *links))


class Graph:
    def __init__(self, book, decisions, sources=()):
        self.day = book.day
        self.nodes = {}
        self.primary_sources = {}
        self.rules = {}
        self.edges = defaultdict(set)
        self.review = defaultdict(set)
        self.provisions = provisions(book)
        for k, p in self.provisions.items():
            self.nodes[k] = digest(asdict(p))
            for ref in p.references:
                # Keep unresolved references visible without projecting their effects.
                self.edges[k].add(("incorporates" if p.incorporates else "cites", ref))
            for i, item in enumerate(p.items, 1):
                self.edges[k].add(("item", digest([i, item])))
            if p.proviso:
                self.edges[k].add(("proviso", digest(p.proviso)))
            for r in p.rules():
                self.add(r)
        for r in supreme(book):
            self.add(r)
        visible = {k: d for k, d in decisions.items() if d["day"] <= book.day}
        self.blocked = set()
        for k, doc in sorted(visible.items()):
            self.nodes[k] = digest(doc)
            for r in constitutional(k, doc):
                joined = link(book, doc, r)
                if joined:
                    self.add(joined)
                else:
                    self.blocked.add((r.kind, r.subject))
        notes = annotate(book, self.provisions, visible, sources)
        self.annotations = len(notes)
        for n in notes:
            self.review[digest(n)].update(n["targets"])

    def add(self, r):
        if not r.authority or any(t["day"] > self.day or not t["hash"] for t in r.authority):
            raise ValueError("unavailable source")
        key = r.identity()
        self.rules[key] = r
        self.edges[key].add(("subject", digest(r.subject)))
        self.edges[key].add(("effect", digest(r.effect)))
        for i, value in enumerate(r.conditions):
            self.edges[key].add(("requires", digest([i, value])))
        for t in r.authority:
            self.edges[key].add(("supported_by", t["id"]))
            self.nodes.setdefault(t["id"], t.get("document", t["hash"]))
            self.primary_sources[t["id"]] = self.nodes[t["id"]]

    def validate(self, key):
        r = self.rules[key]
        if (
            key != r.identity()
            or (r.kind, r.subject) in self.blocked
            or any(
                ("supported_by", t["id"]) not in self.edges[key]
                or self.nodes.get(t["id"]) != self.primary_sources[t["id"]]
                for t in r.authority
            )
            or any(
                ("requires", digest([i, c])) not in self.edges[key]
                for i, c in enumerate(r.conditions)
            )
            or ("effect", digest(r.effect)) not in self.edges[key]
            or ("subject", digest(r.subject)) not in self.edges[key]
        ):
            raise ValueError("broken proof graph")
        return r

    def stats(self):
        def ordered(edges):
            return {k: sorted(v) for k, v in edges.items()}

        return dict(
            provisions=len(self.provisions),
            items=sum(len(p.items) for p in self.provisions.values()),
            provisos=sum(bool(p.proviso) for p in self.provisions.values()),
            incorporates=sum(p.incorporates for p in self.provisions.values()),
            rules=Counter(r.kind for r in self.rules.values()),
            conditional=sum(bool(r.conditions) for r in self.rules.values()),
            edges=Counter(t for v in self.edges.values() for t, _ in v),
            blocked=len(self.blocked),
            annotations=self.annotations,
            graph=digest([self.day, self.nodes, ordered(self.edges), sorted(self.blocked)]),
            review=digest(ordered(self.review)),
        )
