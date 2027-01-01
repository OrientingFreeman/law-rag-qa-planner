"""467. Recompute every leaf under the same ordered premises and source scope."""

from collections import Counter
from dataclasses import asdict, replace
from .proof462_index import Matcher as Previous
from .track432_index import summarize as counts
from .gen408_index import Union
from .gen408_search import search
from .role414_audit import record
from .compound_sources import Join
from .compound_tree import atom, both, either
from .integrated274_proof import validate
from .match366_frame import digest
from .guard456_frame import frame, flags
from .split468_parse import read, GENERAL
from .split468_sources import law, check
from .split468_scope import inspect


def lookup(idx, kind, x, scoped=True):
    # No option text or neighbouring conclusion enters the query.
    hits = {
        (h.key, h.lane, h.number): h for h in idx.sections.rank(x.query, frozenset())
    }
    checks = law(idx, x)
    if not checks and scoped:
        checks = [check(idx, h, x) for _, h in sorted(hits.items())]
    elif not checks:
        checks = [("court_disabled", None, ())]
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
                    "held_opinion",
                    "different_route",
                    "separate_property",
                    "special_statute_pending",
                    "impact_unresolved",
                    "narrower_facts",
                    "court_disabled",
                    "missing_notice",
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
    j = Join(q.text, q.day, "split_" + f.kind)
    atoms = []
    for x, row in zip(f.effects, rows, strict=True):
        if row[0] != "bound" or row != lookup(idx, f.kind, x, scoped)[0]:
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
        self.combined468 = Reader(self)
        self.generic468 = Reader(self, True)
        self.general = Union(self.general, self.generic468)
        self.alignment = Union(self.alignment, self.combined468)

    def report(self, q, previous, old, final, group):
        hits = search(self, q)
        result, checks = self.combined468.scan(q)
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
            if any(self.combined468.evaluate(replace(q, **v))[-1] for v in changes):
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
    """Exercise premise and operator changes outside the exam questions."""
    from .integrated274_core import Query
    from .split468_parse import REACH

    counts = Counter()
    events = []
    notice = "형을 선고하는 경우에는 재판장은 피고인에게 상소기간뿐만 아니라 상소할 법원을 고지해야 한다."
    cases = {
        "notice": (notice, "피고인에게", "검사에게"),
        "guard": (notice, "형을 선고", "유죄판결을 선고"),
        "appeal": (
            "공판의 공개에 관한 규정에 위반한 때에는 항소이유가 된다.",
            "항소이유",
            "항소이유 또는 상고이유",
        ),
        "reach": (REACH, "불가분", "분리 가능한"),
        "custody": (
            "약식명령에 대한 정식재판청구가 제기된 경우 법원이 증거서류와 증거물을 검사에게 반환하지 아니하고 보관하고 있더라도 그 이전에 이미 적법하게 제기된 공소제기의 절차가 위법하지 않다.",
            "적법하게",
            "위법하게",
        ),
        "disposition": (
            "폐지된 형벌에 관한 법령이 당초부터 위헌·무효인 경우 그 법령을 적용하여 공소가 제기된 피고사건에 대하여 법원은 무죄의 판결을 해야 한다.",
            "당초부터",
            "사후에",
        ),
    }
    for name, (s, old, new) in cases.items():
        if old not in s:
            raise ValueError("no mutation")
        for mode, t in (
            ("source", s),
            ("changed", s.replace(old, new)),
            ("restricted", "다만, " + s),
        ):
            state, _, _, p = idx.combined468.evaluate(Query(t, idx.book.day))
            if p and (mode != "source" or not p["truth"]):
                raise ValueError("scope drift")
            counts[mode + "." + state] += 1
            events.append((name, mode, digest(t), digest(p)))
    return dict(counts=counts, fingerprint=digest(events))
