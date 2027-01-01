"""437. Preserve the whole-query baseline and bind each new leaf to its own evidence."""

from collections import Counter
from dataclasses import asdict, replace
from .track432_index import Matcher as Previous, summarize as counts
from .gen408_index import Union
from .gen408_search import search
from .role414_audit import record
from .compound_sources import Join
from .compound_tree import atom, both
from .integrated274_proof import validate
from .match366_frame import digest
from .route372_scope import statute
from .route372_rank import provisions
from .syntax322_index import usable
from . import (
    effect438_forms as forms,
    effect438_reasons as reasons,
    effect438_remedy as remedy,
    effect438_burden as burden,
)


def read(s):
    return forms.read(s) or reasons.read(s) or remedy.read(s) or burden.read(s)


def voice(idx, x):
    for k, row in sorted(provisions(idx)):
        if not k.startswith("cpa.") or not usable(row):
            continue
        f = forms.read(row["text"])
        if f and f.effects[0].query == x.query and (data := statute(idx, k)):
            yield "voice", f.effects[0].positive == x.positive, (data[1],)


def lookup(idx, kind, x):
    checks = []
    hits = {}
    if kind == "voice":
        checks.extend(voice(idx, x))
    elif kind in ("stay", "timing", "objection"):
        checks.append(remedy.lookup(idx, x))
    else:
        evidence = kind in ("proof_burden", "allocation")
        for query in (burden.queries(x) if evidence else (x.query,)):
            for h in idx.sections.rank(query, frozenset()):
                hits.setdefault((h.key, h.number, h.lane), h)
        for _, h in sorted(hits.items()):
            checks.append(
                burden.check(idx, h, x) if evidence else reasons.check(idx, h, kind, x)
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
                    "timing_scope",
                    "appeal_scope",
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
    j = Join(q.text, q.day, "effect_" + f.kind)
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
        f = forms.read(q.text) if self.generic else read(q.text)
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
        self.effects = Reader(self)
        self.voice438 = Reader(self, True)
        self.general = Union(self.general, self.voice438)
        self.alignment = Union(self.alignment, self.effects)

    def report(self, q, previous, old, final, group):
        hits = search(self, q)
        result, checks = self.effects.scan(q)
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
            if any(self.effects.evaluate(replace(q, **v))[-1] for v in changes):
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
        return dict(r, baseline=old["baseline"], focus=old["focus"], leaf_checks=checks)


def summarize(rows):
    return dict(
        counts(rows),
        roles=Counter(
            a["role"] + "." + a["state"]
            for r in rows
            if r["target"]
            for a in r["leaf_checks"]
        ),
    )
