"""443. Keep historical, directional and shared-role evidence in distinct traces."""

from collections import Counter
from dataclasses import asdict, replace
from .effect438_index import Matcher as Previous
from .track432_index import summarize as counts
from .gen408_index import Union
from .gen408_search import search
from .role414_audit import record
from .compound_sources import Join
from .compound_tree import atom, both
from .integrated274_proof import validate
from .match366_frame import digest
from .track432_parse import Burden
from . import effect438_reasons, effect438_remedy, effect438_burden
from .review444_roles import notice, notices, defense
from .review444_degree import STANDARD, assess
from .review444_history import timing


def read(s):
    f = notice(s) or defense(s) or effect438_reasons.read(s) or effect438_remedy.read(s)
    if f and f.kind in ("notice", "defense", "evidence_summary", "timing"):
        return f


def lookup(idx, kind, x):
    checks = []
    hits = {}
    if kind == "notice":
        checks.extend(notices(idx, x))
    elif kind == "timing":
        checks.append(timing(idx, x))
    else:
        if kind == "defense":
            subject, party = x.query.rsplit(x.action + "은", 1)
            b = Burden(subject + "입증", x.action, party.removesuffix("에게있다"))
            queries = effect438_burden.queries(b)
        else:
            queries = (x.query, STANDARD) if x.action == "sufficient" else (x.query,)
        for query in queries:
            for h in idx.sections.rank(query, frozenset()):
                hits.setdefault((h.key, h.number, h.lane), h)
        for _, h in sorted(hits.items()):
            checks.append(
                effect438_burden.check(idx, h, b)
                if kind == "defense"
                else assess(idx, h, x)
            )
    signs = {v for _, v, refs in checks if refs}
    codes = Counter(s for s, _, _ in checks)
    audit = dict(
        leaf=digest(asdict(x)),
        search=digest([asdict(h) for _, h in sorted(hits.items())]),
        checks=codes,
        candidates=len(checks),
        role=x.role if hasattr(x, "role") else x.action,
    )
    if len(signs) > 1:
        state = "conflict"
    elif "restriction" in codes:
        state = "restriction"
    elif not signs:
        state = next(
            (
                k
                for k in (
                    "cross_reference",
                    "different_condition",
                    "sufficiency_continuity",
                    "minimum_only",
                    "continuity",
                    "missing_legislation",
                )
                if k in codes
            ),
            "no_eligible_source" if checks else "no_hit",
        )
    else:
        units = {digest(u): u for _, _, refs in checks for u in refs}
        methods = tuple(sorted({s for s, _, refs in checks if refs}))
        return (
            "bound",
            signs.pop(),
            tuple(units[k] for k in sorted(units)),
            methods,
        ), audit
    return (state, None, (), ()), audit


def prove(idx, q, f, rows):
    if (
        q.day != idx.book.day
        or q.context
        or q.goal
        or q.topic
        or q.hold
        or read(q.text) != f
    ):
        raise ValueError("changed scope")
    j = Join(q.text, q.day, "assessment_" + f.kind)
    atoms = []
    for x, row in zip(f.effects, rows, strict=True):
        if row[0] != "bound" or row != lookup(idx, f.kind, x)[0]:
            raise ValueError("changed support")
        key = digest(asdict(x))
        j.add(key, row[1], row[2])
        atoms.append(atom(key))
    (p,) = j.conclude(atoms[0] if len(atoms) == 1 else both(*atoms))
    if len(p["derivation"]["trace"]) != len(atoms):
        raise ValueError("missing leaf")
    p.update(request=q.key, reading=f.stamp)
    validate(q, p)
    return p


class Reader:
    def __init__(self, index, generic=False):
        self.idx = index
        self.generic = generic

    def scan(self, q):
        if q.day != self.idx.book.day or not q.text.strip():
            raise ValueError("invalid proposition")
        if q.hold or q.context or q.goal or q.topic:
            return ("scope", None, [], None), []
        f = notice(q.text) if self.generic else read(q.text)
        if not f:
            return ("unsupported", None, [], None), []
        pairs = [lookup(self.idx, f.kind, x) for x in f.effects]
        rows = [r for r, a in pairs]
        audit = [dict(a, state=r[0]) for r, a in pairs]
        states = {r[0] for r in rows}
        if states == {"bound"}:
            return ("proved", f, rows, prove(self.idx, q, f, rows)), audit
        state = next(
            (k for k in ("conflict", "restriction", "bound") if k in states), rows[0][0]
        )
        return ("partial" if state == "bound" else state, f, rows, None), audit

    def evaluate(self, q):
        return self.scan(q)[0]


class Matcher(Previous):
    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.assessment = Reader(self)
        self.generic444 = Reader(self, True)
        self.general = Union(self.general, self.generic444)
        self.alignment = Union(self.alignment, self.assessment)

    def report(self, q, previous, old, final, group):
        hits = search(self, q)
        result, checks = self.assessment.scan(q)
        changes = []
        if result[-1]:
            changes = [
                dict(context="별건"),
                dict(hold="보류"),
                dict(goal="별건"),
                dict(topic="별건"),
                dict(text="다만, " + q.text),
                dict(text="“" + q.text + "”"),
                dict(text="예외적으로 " + q.text),
            ]
            if any(self.assessment.evaluate(replace(q, **v))[-1] for v in changes):
                raise ValueError("scope drift")
        r = record(
            q,
            previous,
            old,
            final,
            group,
            result,
            hits,
            ["baseline"] * len(hits),
            len(changes),
        )
        return dict(
            r,
            baseline=old["baseline"],
            focus=old["focus"],
            leaf_checks=checks,
            review_recovered=r["target"]
            and not r["pending"]
            and old["state"] == "proved"
            and previous["review"],
        )


def summarize(rows):
    return dict(
        counts(rows),
        review_recovered=sum(r["review_recovered"] for r in rows),
        roles=Counter(
            a["role"] + "." + a["state"]
            for r in rows
            if r["target"]
            for a in r["leaf_checks"]
        ),
    )
