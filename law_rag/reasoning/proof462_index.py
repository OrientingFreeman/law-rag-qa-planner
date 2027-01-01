"""461. Recompute every leaf under the same ordered premises and source scope."""

from collections import Counter
from dataclasses import asdict, replace
from .guard456_index import Matcher as Previous
from .track432_index import summarize as counts
from .gen408_index import Union
from .gen408_search import search
from .role414_audit import record
from .compound_sources import Join
from .compound_tree import atom, both
from .integrated274_proof import validate
from .match366_frame import digest
from .guard456_frame import frame, flags
from .proof462_authority import read
from .proof462_authority import check


def lookup(idx, kind, x, scoped=True):
    # No option text or neighbouring conclusion enters the query.
    hits = {
        (h.key, h.lane, h.number): h for h in idx.sections.rank(x.query, frozenset())
    }
    checks = [check(idx, h, x, scoped) for _, h in sorted(hits.items())]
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
                    "distinct_requirement",
                    "unallocated",
                    "sections_missing",
                    "different_guard",
                    "continuity",
                    "item_or_history",
                    "unsupported_reference",
                    "different_effect",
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
    j = Join(q.text, q.day, "proof_" + f.kind)
    atoms = []
    for x, row in zip(f.effects, rows, strict=True):
        if row[0] != "bound" or row != lookup(idx, f.kind, x, scoped)[0]:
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
        f = read(q.text)
        if self.generic and f and f.kind != "terminal":
            f = None
        if not f:
            return ("unsupported", None, [], None), []
        pairs = [lookup(self.idx, f.kind, x, not self.generic) for x in f.effects]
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
        self.combined462 = Reader(self)
        self.generic462 = Reader(self, True)
        self.general = Union(self.general, self.generic462)
        self.alignment = Union(self.alignment, self.combined462)

    def report(self, q, previous, old, final, group):
        hits = search(self, q)
        result, checks = self.combined462.scan(q)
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
            if any(self.combined462.evaluate(replace(q, **v))[-1] for v in changes):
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
    """Synthetic controls on applicability, separate from exam responses."""
    from .integrated274_core import Query

    events = []
    counts = Counter()
    cases = {
        "trust": (
            "검사가 피고인의 자필진술서를 유죄의 증거로 제출하는 경우 그 진술서의 특신상태에 대한 입증책임은 검사에게 있다.",
            "특신상태",
            "진정성립",
        ),
        "buyer": (
            "피고인이 금반지를 편취했다고 자백한 경우 피고인으로부터 그 금반지를 매입했다는 참고인의 진술이 제출된 경우에는 피고인의 자백에 대한 보강증거가 될 수 있다.",
            "피고인으로부터",
            "제삼자로부터",
        ),
        "motive": (
            "피고인이 주거침입사실을 자백한 경우 주거침입행위의 동기에 관한 참고인의 전문진술이 제출된 경우에는 피고인의 자백에 대한 보강증거가 될 수 없다.",
            "동기",
            "목격",
        ),
        "observation": (
            "피고인이 간통사실을 자백한 경우 그 범행 일시경에 가출과 외박이 잦아 의심을 하게 되었다는 남편의 진술조서가 제출된 경우에는 피고인의 자백에 대한 보강증거가 될 수 있다.",
            "범행 일시경",
            "범행 수년 전",
        ),
    }
    for name, (s, old, new) in cases.items():
        if old not in s:
            raise ValueError("empty mutation")
        for mode, t in (
            ("source", s),
            ("changed", s.replace(old, new)),
            ("exception", "다만, " + s),
        ):
            state, _, _, p = idx.combined462.evaluate(Query(t, idx.book.day))
            if p and (mode != "source" or not p["truth"]):
                raise ValueError("scope leaked")
            counts[mode + "." + state] += 1
            events.append((name, mode, digest(t), digest(p)))
    return dict(counts=counts, fingerprint=digest(events))
