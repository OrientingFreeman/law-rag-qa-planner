"""407. Add complete independent proofs without weakening vetoes or masking conflicts."""

from dataclasses import asdict, replace
from .compound_tree import Formula, atom, both
from .compound_signed import Support, decide
from .meaning_norm import proof
from .integrated274_proof import validate
from .link402_index import Matcher as Previous
from .gen408_search import search
from .gen408_sources import inspect, lookup, read, digest
from .gen408_audit import record


class Reader:
    def __init__(self, index):
        self.index = index

    def scan(self, q):
        hits = search(self.index, q)
        inspected = [inspect(self.index, h) for h in hits]
        return hits, [s for s, _ in inspected], [a for _, a in inspected if a]

    def evaluate(self, q):
        hits, _, sources = self.scan(q)
        if q.hold or q.goal or q.context or q.topic:
            return "scope", None, [], None
        f = read(q.text)
        rows = [lookup(f, leaf, sources) for leaf in f.effects] if f else []
        if not hits:
            return "no_hit", f, rows, None
        if not f:
            return "unsupported", None, [], None
        if not sources:
            return "no_eligible_source", f, rows, None
        states = {r[0] for r in rows}
        if states == {"bound"}:
            return "proved", f, rows, combine(q, f, rows)
        state = next(
            s
            for s in (
                "conflict",
                "restriction",
                "bound",
                "condition",
                "effect",
                "missing",
            )
            if s in states
        )
        return ("partial" if state == "bound" else state), f, rows, None


class Union:
    def __init__(self, prior, fresh):
        self.prior = prior
        self.fresh = fresh

    def evaluate(self, q):
        old = self.prior.evaluate(q)
        new = self.fresh.evaluate(q)
        if "conflict" in (old[0], new[0]) or (
            old[-1] and new[-1] and old[-1]["truth"] != new[-1]["truth"]
        ):
            return "conflict", None, [], None
        if old[0] in ("scope", "restriction") or old[-1] or not new[-1]:
            return old
        return new


class Matcher(Previous):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fresh = Reader(self)
        self.general = Union(self.general, self.fresh)
        self.alignment = Union(self.alignment, self.fresh)

    def report(self, q, previous, old, final, group):
        result = self.fresh.evaluate(q)
        hits, screens, _ = self.fresh.scan(q)
        controls = 0
        if result[-1]:
            for other in (
                replace(q, context="다른 사건"),
                replace(q, goal="별건"),
                replace(q, topic="다른 쟁점"),
                replace(q, text="오직 " + q.text),
                replace(q, text="다만, " + q.text),
                replace(q, text="“" + q.text + "”"),
                replace(q, text="다음날부터 " + q.text),
            ):
                if self.fresh.evaluate(other)[-1]:
                    raise ValueError("scope leaked")
                controls += 1
        return record(q, previous, old, final, group, result, hits, screens, controls)


def combine(q, formula, rows):
    if formula != read(q.text):
        raise ValueError("different claim")
    method = "independent_clauses"
    scope = digest([q.text, q.day, method])
    units = {}
    leaves = []
    supports = []
    for effect, (state, value, refs, methods) in zip(
        formula.effects, rows, strict=True
    ):
        if state != "bound" or type(value) is not bool or not methods or not refs:
            raise ValueError("incomplete semantic proof")
        key = digest(asdict(effect))
        sources = {digest(u): u for u in refs}
        units.update(sources)
        leaves.append(atom(key))
        supports.append(Support(key, value, tuple(sources), scope))
    op = both
    tree = Formula(leaves[0] if len(leaves) == 1 else op(*leaves))
    result = decide(tree, scope, supports)
    if not result or len(result["trace"]) != len(leaves):
        raise ValueError("incomplete or duplicate effect")
    p = proof(
        q.text,
        method,
        result["truth"],
        list(units.values()),
        request=q.key,
        tree=asdict(tree),
        derivation=result,
        reading=formula.stamp,
        alignment=[r[3] for r in rows],
    )
    validate(q, p)
    return p
