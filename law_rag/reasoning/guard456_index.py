"""455. Recompute every leaf under the same ordered premises and source scope."""

from collections import Counter
from dataclasses import asdict, replace
from .scope450_index import Matcher as Previous
from .track432_index import summarize as counts
from .gen408_index import Union
from .gen408_search import search
from .role414_audit import record
from .compound_sources import Join
from .compound_tree import atom, both
from .integrated274_proof import validate
from .match366_frame import digest
from .guard456_frame import frame, flags
from .guard456_logic import read
from .guard456_authority import check
from .route372_rank import provisions
from .route372_scope import statute
from .syntax322_index import usable
from .match366_frame import surface


def lookup(idx, kind, x, scoped=True):
    # Extra retrieval using a single clause can never replace the entire
    # premise check. Keep every distinct section and its original stamp.
    queries = [x.query, *[g[1] for g in x.guards if len(g[1]) >= 14]]
    hits = {}
    for query in queries:
        for h in idx.sections.rank(query, frozenset()):
            hits.setdefault((h.key, h.lane, h.number), h)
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
                    "narrower_facts",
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
    j = Join(q.text, q.day, "guard_" + f.kind)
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
        if self.generic and f and f.kind != "ordered":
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
        self.combined456 = Reader(self)
        self.generic456 = Reader(self, True)
        self.general = Union(self.general, self.generic456)
        self.alignment = Union(self.alignment, self.combined456)

    def report(self, q, previous, old, final, group):
        hits = search(self, q)
        result, checks = self.combined456.scan(q)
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
            if any(self.combined456.evaluate(replace(q, **v))[-1] for v in changes):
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
    """Law-derived controls. Do not confuse these with answers to unseen questions."""
    from .integrated274_core import Query

    results = Counter()
    runs = []
    for key, row in sorted(provisions(idx)):
        if not usable(row) or not statute(idx, key):
            continue
        s = surface(row["text"])
        f = read(s)
        if not f or f.kind != "ordered" or len(f.effects[0].guards) != 1:
            continue
        first = frame(s).parts[0].clause
        if first.marker.rstrip(",") not in ("경우에는", "때에는"):
            continue
        root = first.marker.rstrip(",")[:-2]
        body = s[first.end :]
        variants = {
            "same": first.body + root + "에, " + body,
            "only": first.body + root + "에만" + body,
            "even": first.body + root + "에도" + body,
            "removed": body,
            "exception": s + ". 다만, 특별한 사정이 있는 경우에는 제외한다.",
        }
        variants["time"] = first.body + root + "에는다음날" + body
        for source, target in (
            ("법원은", "검사는"),
            ("검사는", "법원은"),
            ("피고인은", "변호인은"),
            ("변호인은", "피고인은"),
        ):
            if source in s:
                variants["actor"] = s.replace(source, target, 1)
                break
        for mode, t in variants.items():
            p = idx.generic456.evaluate(Query(t, idx.book.day))[-1]
            used = bool(p and key in p["ids"])
            if used and (mode != "same" or not p["truth"]):
                raise ValueError("condition escaped")
            results[mode + (".matched" if used else ".held")] += 1
            runs.append((key, mode, digest(t), digest(p)))
    return dict(counts=results, fingerprint=digest(runs))
