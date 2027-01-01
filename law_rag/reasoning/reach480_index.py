"""479. Rebind conditional and direct proofs separately before union."""

from collections import Counter
from dataclasses import asdict, replace
from .bind474_index import Matcher as Previous
from .track432_index import summarize as counts
from .gen408_index import Union
from .gen408_search import search
from .role414_audit import record
from .compound_sources import Join
from .compound_tree import atom, both, either
from .integrated274_proof import validate
from .match366_frame import digest
from .guard456_frame import frame, flags
from .reach480_parse import read, GENERAL
from .reach480_sources import support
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
                    "different_boundary",
                    "outside_edition",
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
        or (not scoped and f.kind not in GENERAL)
    ):
        raise ValueError("changed scope")
    j = Join(q.text, q.day, "reach_" + f.kind)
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
        self.combined480 = Reader(self)
        self.generic480 = Reader(self, True)
        self.general = Union(self.general, self.generic480)
        self.alignment = Union(self.alignment, self.combined480)

    def report(self, q, previous, old, final, group):
        hits = search(self, q)
        result, checks = self.combined480.scan(q)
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
            if any(self.combined480.evaluate(replace(q, **v))[-1] for v in changes):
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
    """Paired tests check polarity and scope without using any exam key."""
    from .integrated274_core import Query

    samples = (
        (
            "포괄일죄의 관계에 있는 범행의 일부에 대하여 약식명령이 확정된 경우 약식명령의 기판력의 기준시점은 발령시이다.",
            "발령시",
            "확정시",
            "포괄일죄",
            "경합범",
        ),
        (
            "항소이유서 미제출을 이유로 항소법원이 항소기각결정을 한 경우 기판력의 기준시점은 항소기각결정시이다.",
            "항소기각결정시",
            "제1심판결선고시",
            "미제출",
            "지연제출",
        ),
        (
            "항소이유서 미제출을 이유로 한 항소기각결정에 대하여는 즉시항고를 할 수 있다.",
            "즉시항고",
            "상고",
            "결정",
            "판결",
        ),
        (
            "경합범으로 동시에 기소된 사건에서 선고된 일부유죄, 일부무죄의 제1심판결에 대하여 검사만이 무죄부분에 대하여 항소한 경우 항소심에서 이를 파기할 때에는 무죄부분만 파기해야 한다.",
            "무죄부분만",
            "유죄부분까지",
            "검사만이",
            "쌍방이",
        ),
        (
            "피고인은 유죄판결에 대하여 상소를 제기하지 아니하고 배상명령에 대하여만 상소 제기기간에 즉시항고를 할 수 있다.",
            "있다",
            "없다",
            "피고인은",
            "피해자는",
        ),
        (
            "배상명령에 대한 즉시항고 제기 후 상소권자의 적법한 상소가 있는 경우 즉시항고는 취하된 것으로 본다.",
            "취하된 것으로 본다",
            "효력을 유지한다",
            "적법한",
            "부적법한",
        ),
        (
            "유죄판결에 대한 상소가 제기된 경우 배상명령은 피고사건과 함께 상소심으로 이심된다.",
            "이심된다",
            "이심되지 않는다",
            "유죄판결",
            "무죄판결",
        ),
    )
    events = []
    counts = Counter()
    for raw, old, new, guard, change in samples:
        if raw.count(old) != 1 or raw.count(guard) != 1:
            raise ValueError("invalid pair")
        for mode, t, expected in (
            ("positive", raw, True),
            ("negative", raw.replace(old, new), False),
            ("different", raw.replace(guard, change), None),
            ("qualified", "예외적으로 " + raw, None),
        ):
            state, _, _, p = idx.combined480.evaluate(Query(t, idx.book.day))
            observed = p["truth"] if p else None
            if observed is not expected:
                raise ValueError("scope or polarity drift: " + mode + " " + state)
            counts[mode + "." + state] += 1
            events.append((mode, digest(t), digest(p)))
    return dict(counts=counts, fingerprint=digest(events))
