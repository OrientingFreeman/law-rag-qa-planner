"""473. Rebind conditional and direct proofs separately before union."""

from collections import Counter
from dataclasses import asdict, replace
from .split468_index import Matcher as Previous
from .track432_index import summarize as counts
from .gen408_index import Union
from .gen408_search import search
from .role414_audit import record
from .compound_sources import Join
from .compound_tree import atom, both, either
from .integrated274_proof import validate
from .match366_frame import digest
from .guard456_frame import frame, flags
from .bind474_parse import read, GENERAL
from .bind474_sources import support
from .split468_scope import inspect


def lookup(idx, x, scoped=True):
    # No option text or neighbouring conclusion enters the query.
    hits = {
        (h.key, h.lane, h.number): h for h in idx.sections.rank(x.query, frozenset())
    }
    checks = support(idx, x, [hits[k] for k in sorted(hits)], not scoped)
    signs = {v for _, v, refs in checks if refs}
    codes = Counter(s for s, _, _ in checks)
    audit = dict(
        leaf=digest(asdict(x)),
        search=digest([asdict(h) for _, h in sorted(hits.items())]),
        checks=codes,
        candidates=len(checks),
        role=x.action,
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
                    "missing_parallel_holding",
                    "review_disabled",
                    "continuity",
                    "unsupported_reference",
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


def prove(idx, q, f, rows, scoped=True):
    if (
        q.day != idx.book.day
        or q.context
        or q.goal
        or q.topic
        or q.hold
        or read(q.text) != f
    ):
        raise ValueError("changed scope")
    j = Join(q.text, q.day, "bind_" + f.kind)
    atoms = []
    for x, row in zip(f.effects, rows, strict=True):
        if row[0] != "bound" or row != lookup(idx, x, scoped)[0]:
            raise ValueError("changed support")
        key = digest(asdict(x))
        j.add(key, row[1], row[2])
        atoms.append(atom(key))
    if f.operator not in ("and", "or"):
        raise ValueError("unknown connective")
    join = both if f.operator == "and" else either
    (p,) = j.conclude(atoms[0] if len(atoms) == 1 else join(*atoms))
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
        f = read(q.text)
        if self.generic and f and f.kind not in GENERAL:
            f = None
        if not f:
            return ("unsupported", None, [], None), []
        pairs = [lookup(self.idx, x, not self.generic) for x in f.effects]
        rows = [r for r, a in pairs]
        audit = [dict(a, state=r[0]) for r, a in pairs]
        states = {r[0] for r in rows}
        if states == {"bound"}:
            return (
                "proved",
                f,
                rows,
                prove(self.idx, q, f, rows, not self.generic),
            ), audit
        state = next(
            (k for k in ("conflict", "restriction", "bound") if k in states), rows[0][0]
        )
        return ("partial" if state == "bound" else state, f, rows, None), audit

    def evaluate(self, q):
        return self.scan(q)[0]


class Matcher(Previous):
    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self.combined474 = Reader(self)
        self.generic474 = Reader(self, True)
        self.general = Union(self.general, self.generic474)
        self.alignment = Union(self.alignment, self.combined474)

    def report(self, q, previous, old, final, group):
        hits = search(self, q)
        result, checks = self.combined474.scan(q)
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
            if any(self.combined474.evaluate(replace(q, **v))[-1] for v in changes):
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
        structure = frame(q.text)
        return dict(
            r,
            features=flags(structure),
            exclusions=inspect(q.text).cues,
            blocked_by=inspect(q.text).stop,
            structure=digest(asdict(structure)) if structure else None,
            baseline=old["baseline"],
            focus=old["focus"],
            leaf_checks=checks,
        )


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


def probes(idx):
    """Exercise both signs, different actors, and non-equivalent burdens."""
    from .integrated274_core import Query

    events = []
    counts = Counter()
    for s, old, new in (
        (
            "공소가 제기된 범죄사실에 관한 증명책임은 검사에게 있다.",
            "공소가 제기된 범죄사실",
            "몰수 사유",
        ),
        (
            "피고인이 알리바이를 주장하는 경우에는 이에 관한 입증책임은 검사에게 있다.",
            "입증책임",
            "자료제출책임",
        ),
        ("고소취소의 대리는 허용된다.", "고소취소", "고발취소"),
        ("고발의 대리는 허용되지 않는다.", "고발", "공판출석"),
    ):
        opposite = (
            s.replace("검사에게", "피고인에게")
            if "검사에게" in s
            else (
                s.replace("허용된다", "허용되지 않는다")
                if "허용된다" in s
                else s.replace("허용되지 않는다", "허용된다")
            )
        )
        for mode, t, expected in (
            ("positive", s, True),
            ("negative", opposite, False),
            ("different", s.replace(old, new), None),
            ("qualified", "다만, " + s, None),
        ):
            state, _, _, p = idx.combined474.evaluate(Query(t, idx.book.day))
            if p and p["truth"] is not expected:
                raise ValueError("changed scope or polarity")
            counts[mode + "." + state] += 1
            events.append((mode, digest(t), digest(p)))
    return dict(counts=counts, fingerprint=digest(events))
