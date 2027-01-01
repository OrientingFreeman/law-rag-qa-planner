"""485. Rebind procedural and evidentiary conclusions separately before union."""

from collections import Counter
from dataclasses import asdict, replace
from .reach480_index import Matcher as Previous
from .track432_index import summarize as counts
from .gen408_index import Union
from .gen408_search import search
from .role414_audit import record
from .compound_sources import Join
from .compound_tree import atom, both, either
from .integrated274_proof import validate
from .match366_frame import digest
from .guard456_frame import frame, flags
from .issue486_parse import read, GENERAL
from .issue486_sources import support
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
                    "missing_holding",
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
    j = Join(q.text, q.day, "issue_" + f.kind)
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
        self.combined486 = Reader(self)
        self.generic486 = Reader(self, True)
        self.general = Union(self.general, self.generic486)
        self.alignment = Union(self.alignment, self.combined486)

    def report(self, q, previous, old, final, group):
        hits = search(self, q)
        result, checks = self.combined486.scan(q)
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
            if any(self.combined486.evaluate(replace(q, **v))[-1] for v in changes):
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
            "검사가 서증을 증거로 제출한 경우 그 서증의 증거능력에 대한 입증책임은 검사에게 있다.",
            "검사에게",
            "피고인에게",
            "검사가",
            "법원이",
        ),
        (
            "피고인의 직접적인 범죄동기가 아닌 동기를 공소장에 기재하는 것만으로는 공소장일본주의에 위반되지 않는다.",
            "위반되지 않는다",
            "위반된다",
            "동기를",
            "전과를",
        ),
        (
            "공소장에는 제1항에 규정한 서류 외에 사건에 관하여 법원에 예단이 생기게 할 수 있는 서류 기타 물건을 첨부하거나 그 내용을 인용하여서는 아니된다.",
            "하여서는 아니된다",
            "할 수 있다",
            "제1항",
            "제2항",
        ),
        (
            "주취정도를 계산하기 위하여 위드마크 공식을 사용하는 경우 그 전제사실의 입증은 엄격한 증명의 대상이다.",
            "엄격한",
            "자유로운",
            "위드마크",
            "다른",
        ),
        (
            "몰수·추징 사유의 거증책임은 검사에게 있다.",
            "검사에게",
            "피고인에게",
            "몰수·추징",
            "특별법상 몰수·추징",
        ),
        (
            "검사가 피고인의 자필진술서를 유죄의 증거로 제출하는 경우 그 진술서의 성립의 진정에 관한 거증책임은 검사에게 있다.",
            "검사에게",
            "피고인에게",
            "자필진술서",
            "진술조서",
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
            state, _, _, p = idx.combined486.evaluate(Query(t, idx.book.day))
            observed = p["truth"] if p else None
            if observed is not expected:
                raise ValueError("scope or polarity drift: " + mode + " " + state)
            counts[mode + "." + state] += 1
            events.append((mode, digest(t), digest(p)))
    return dict(counts=counts, fingerprint=digest(events))
