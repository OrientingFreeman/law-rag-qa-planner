"""431. Every assertion has its own search, evidence and signed trace."""

from collections import Counter
from dataclasses import asdict, replace
from .scene426_index import Matcher as Previous
from .gen408_index import Union
from .gen408_search import search
from .gen408_audit import summarize as counts
from .role414_audit import record
from .compound_sources import Join
from .compound_tree import atom, both
from .integrated274_proof import validate
from .match366_frame import digest
from .track432_parse import read, sentence, Status
from .track432_sources import retrieve, legislation, holding


def lookup(idx, x):
    hits = retrieve(idx, x)
    direct = legislation(idx, x)
    checks = [direct] + [holding(idx, h, x) for h in hits]
    reasons = [k for k, _, _ in checks]
    signs = {v for _, v, refs in checks if refs}
    audit = dict(
        leaf=digest(asdict(x)),
        search=digest([asdict(h) for h in hits]),
        candidates=len(hits),
        checks=Counter(reasons),
    )
    if len(signs) > 1:
        state = "conflict"
    elif "restriction" in reasons:
        state = "restriction"
    elif isinstance(x, Status) and not direct[-1]:
        state = "missing_legislation"
    elif not signs:
        state = "no_eligible_source" if hits else "no_hit"
    else:
        units = {digest(u): u for _, _, refs in checks for u in refs}
        methods = tuple(sorted({k for k, _, refs in checks if refs}))
        return (
            "bound",
            signs.pop(),
            tuple(units[k] for k in sorted(units)),
            methods,
        ), audit
    return (state, None, (), ()), audit


def prove(idx, q, f, rows):
    if f != read(q.text) or q.hold or q.topic or q.context or q.goal:
        raise ValueError("changed comparison")
    j = Join(q.text, q.day, "scoped_comparison")
    leaves = []
    for x, (state, v, refs, methods) in zip(f.effects, rows, strict=True):
        if state != "bound" or not refs or type(v) != bool or not methods:
            raise ValueError("missing leaf")
        if isinstance(x, Status) and not any(
            u.get("procedure") == asdict(x.scope)
            and x.compare(u.get("classification")) is v
            for u in refs
        ):
            raise ValueError("detached procedure")
        if lookup(idx, x)[0] != (state, v, refs, methods):
            raise ValueError("incomplete or changed authority")
        key = digest(asdict(x))
        j.add(key, v, refs)
        leaves.append(atom(key))
    (p,) = j.conclude(leaves[0] if len(leaves) == 1 else both(*leaves))
    if len(p["derivation"]["trace"]) != len(f.effects):
        raise ValueError("collapsed assertion")
    p.update(request=q.key, reading=f.stamp)
    validate(q, p)
    return p


class Reader:
    def __init__(self, index):
        self.idx = index

    def scan(self, q):
        if q.day != self.idx.book.day or not q.text.strip():
            raise ValueError("invalid proposition")
        if q.hold or q.goal or q.topic or q.context:
            return ("scope", None, [], None), []
        f = read(q.text)
        if not f:
            return ("unsupported", None, [], None), []
        pairs = [lookup(self.idx, x) for x in f.effects]
        rows = [r for r, _ in pairs]
        audit = [dict(a, state=r[0]) for r, a in pairs]
        states = {r[0] for r in rows}
        if states == {"bound"}:
            return ("proved", f, rows, prove(self.idx, q, f, rows)), audit
        state = next(
            k
            for k in (
                "conflict",
                "restriction",
                "bound",
                "missing_legislation",
                "no_eligible_source",
                "no_hit",
            )
            if k in states
        )
        return ("partial" if state == "bound" else state, f, rows, None), audit

    def evaluate(self, q):
        return self.scan(q)[0]

    def controls(self, q, result):
        _, f, rows, p = result
        if not p:
            return 0
        changes = [
            dict(hold="확인"),
            dict(topic="별건"),
            dict(goal="별건"),
            dict(context="별건"),
            dict(text="다만, " + q.text),
            dict(text="항상 " + q.text),
            dict(text="“" + q.text + "”"),
        ]
        if any(self.evaluate(replace(q, **k))[-1] for k in changes):
            raise ValueError("scope drift")
        n = len(changes)
        for x, r in zip(f.effects, rows, strict=True):
            if not isinstance(x, Status):
                continue
            for other, value in (
                (x, r[1]),
                (replace(x, positive=not x.positive), not r[1]),
            ):
                test = self.evaluate(replace(q, text=sentence(other)))[-1]
                if (
                    not test
                    or test["truth"] != value
                    or not {u["id"] for u in r[2]} == set(test["ids"])
                ):
                    raise ValueError("sibling dependence")
                n += 1
        return n


class Matcher(Previous):
    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.tracks = Reader(self)
        self.alignment = Union(self.alignment, self.tracks)

    def report(self, q, previous, old, final, group):
        hits = search(self, q)
        result, audit = self.tracks.scan(q)
        controls = self.tracks.controls(q, result)
        # Preserve the whole-claim manifest. Leaf searches are logged separately.
        row = record(
            q,
            previous,
            old,
            final,
            group,
            result,
            hits,
            ["baseline"] * len(hits),
            controls,
        )
        return dict(
            row, baseline=old["baseline"], focus=old["focus"], leaf_checks=audit
        )


def summarize(rows):
    targets = [r for r in rows if r["target"]]
    return dict(
        counts(rows),
        readings=Counter(r["reading"] for r in targets if r["reading"]),
        leaves=Counter(a["state"] for r in targets for a in r["leaf_checks"]),
        added=Counter(r["reading"] or "other" for r in targets if not r["pending"]),
    )
