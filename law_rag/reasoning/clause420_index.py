"""419. Evaluate each consequence with its own clause-bound evidence."""

from collections import Counter
from dataclasses import asdict, replace
import re
from .gen408_index import Union
from .role414_index import Matcher as Previous
from .gen408_search import search
from .compound_sources import Join
from .compound_tree import atom, both
from .integrated274_proof import validate
from .ratio396_read import contested
from .ratio396_spans import clauses, numbered
from .link402_cite import verify
from .link402_quote import constitution
from .route372_scope import statute
from .route372_rank import provisions
from .syntax322_index import usable
from .match366_frame import digest, surface
from .clause420_scope import analyze, features
from .clause420_guard import read, compare
from . import clause420_appeal as appeal
from .role414_audit import record
from .gen408_audit import summarize as counts


def inspect(idx, h, kind):
    if h.lane == "law":
        data = statute(idx, h.key)
        if not data or not usable(data[0]) or h.key.startswith("jury."):
            return "dependent_law", ()
        s = data[0]["text"]
        if digest(s) != h.stamp:
            raise ValueError("changed statute")
        f = read(s)
        if not f or kind != f.kind or len(f.effects) != 1:
            return "other_law", ()
        return "statute", ((f.effects[0], (data[1],)),)
    d = idx.book.tl.docs.get(h.key)
    if not d or contested(d, idx, h.key):
        return "review", ()
    fields = numbered(d, h)
    if not fields or not fields["summary"]:
        return "sections", ()
    s = surface(fields["summary"].raw)
    if kind == "conditional":
        f = read(s)
        if (
            not f
            or len(f.effects) != 1
            or re.search("사례|적극|소극|한정", fields["issue"].raw)
        ):
            return "other_holding", ()
        found = [p for p in clauses(d) if p.kind == "principle" and p.text == s]
        if len(found) != 1:
            return "crosscheck", ()
        part = found[0]
        effects = f.effects
    elif not appeal.TITLE.fullmatch(surface(fields["issue"].raw)):
        return "other_issue", ()
    state, refs = verify(idx, fields["articles"].raw, d["day"], constitution)
    if not refs:
        return state, ()
    if kind == "appeal_scope":
        result = appeal.anchor(idx, fields, d, refs)
        if not result:
            return "crosscheck", ()
        part, effects = result
    unit = dict(
        id=h.key,
        day=d["day"],
        ref=d["ref"],
        hash=part.raw_hash,
        document=digest(d),
        span=[part.start, part.end],
        sections={k: v.stamp for k, v in fields.items()},
        binding=digest([asdict(x) for x in effects]),
    )
    return kind, tuple((x, (unit, *refs)) for x in effects)


def lookup(kind, leaf, facts):
    refs = {}
    signs = set()
    reasons = set()
    for candidate, units in facts:
        if kind == "appeal_scope":
            if candidate.portion != leaf.portion:
                continue
            state, value = "bound", candidate.reverse == leaf.reverse
        else:
            state, value = compare(leaf, candidate)
        reasons.add(state)
        if value is not None:
            signs.add(value)
            refs.update((digest(u), u) for u in units)
    if len(signs) > 1:
        return "conflict", None, (), ()
    if "restricted" in reasons:
        return "restriction", None, (), ()
    if not signs:
        return (
            next((s for s in ("guard", "effect") if s in reasons), "missing"),
            None,
            (),
            (),
        )
    return "bound", signs.pop(), tuple(refs[k] for k in sorted(refs)), (kind,)


def prove(q, f, rows):
    if (read(q.text) or appeal.read(q.text)) != f:
        raise ValueError("claim mismatch")
    j = Join(q.text, q.day, "clause_" + f.kind)
    atoms = []
    for x, (state, v, refs, _) in zip(f.effects, rows, strict=True):
        if state != "bound" or not refs:
            raise ValueError("missing independent support")
        key = digest(asdict(x))
        j.add(key, v, refs)
        atoms.append(atom(key))
    (p,) = j.conclude(atoms[0] if len(atoms) == 1 else both(*atoms))
    if len(p["derivation"]["trace"]) != len(atoms):
        raise ValueError("collapsed effects")
    p.update(
        request=q.key,
        reading=f.stamp,
        clauses=digest([asdict(c) for c in analyze(q.text)]),
    )
    validate(q, p)
    return p


class Reader:
    def __init__(self, index, scoped=False):
        self.index = index
        self.scoped = scoped

    def scan(self, q):
        hits = search(self.index, q)
        if q.hold or q.topic or q.goal or q.context:
            return ("scope", None, [], None), hits, []
        f = read(q.text) or (appeal.read(q.text) if self.scoped else None)
        if not f:
            return (
                ("unsupported" if hits else "no_hit", None, [], None),
                hits,
                ["unparsed"] * len(hits),
            )
        checked = [inspect(self.index, h, f.kind) for h in hits]
        pool = [u for _, facts in checked for u in facts]
        rows = [lookup(f.kind, x, pool) for x in f.effects]
        states = {r[0] for r in rows}
        p = None
        if states == {"bound"}:
            state = "proved"
            p = prove(q, f, rows)
        elif not pool:
            state = "no_eligible_source" if hits else "no_hit"
        elif "bound" in states and not {"conflict", "restriction"} & states:
            state = "partial"
        else:
            state = next(
                x
                for x in ("conflict", "restriction", "guard", "effect", "missing")
                if x in states
            )
        return (state, f, rows, p), hits, [s for s, _ in checked]

    def evaluate(self, q):
        return self.scan(q)[0]


class Matcher(Previous):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.clauses = Reader(self)
        self.scoped_clauses = Reader(self, True)
        self.general = Union(self.general, self.clauses)
        self.alignment = Union(self.alignment, self.scoped_clauses)

    def report(self, q, previous, old, final, group):
        result, hits, checks = self.scoped_clauses.scan(q)
        controls = 0
        if result[-1]:
            for change in (
                dict(context="별건"),
                dict(goal="별건"),
                dict(hold="보류"),
                dict(topic="별건"),
                dict(text="다만, " + q.text),
                dict(text="오직 " + q.text),
                dict(text="“" + q.text + "”"),
            ):
                if self.scoped_clauses.evaluate(replace(q, **change))[-1]:
                    raise ValueError("scope drift")
                controls += 1
        row = record(q, previous, old, final, group, result, hits, checks, controls)
        parts = analyze(q.text)
        return dict(
            row,
            baseline=old["prior"],
            focus=old["prior"] == "unsupported" and "condition" in old["markers"],
            features=features(parts),
            partition=digest([asdict(x) for x in parts]),
            segments=len(parts),
        )


def summarize(rows):
    focus = [r for r in rows if r["target"] and r["focus"]]
    return dict(
        counts(rows),
        focus=len(focus),
        features=Counter(m for r in focus for m in r["features"]),
        typed=Counter(r["reading"] for r in focus if r["reading"]),
        added=Counter(
            r["reading"] or "other" for r in rows if r["target"] and not r["pending"]
        ),
        remaining=Counter(r["baseline"] for r in rows if r["pending"]),
    )


def probes(idx):
    """Independent from exam scoring. Never remove a qualifier in a proof."""
    from .integrated274_core import Query

    results = Counter()
    runs = []
    for k, row in sorted(provisions(idx)):
        if k.startswith("jury.") or not usable(row) or not statute(idx, k):
            continue
        raw = surface(row["text"])
        if raw.count("경우에는") != 1:
            continue
        f = read(raw)
        if not f or len(f.effects) != 1:
            continue
        for name, marker in (
            ("same", "경우,"),
            ("only", "경우에만"),
            ("even", "경우에도"),
        ):
            q = Query(raw.replace("경우에는", marker), idx.book.day)
            state, _, _, p = idx.clauses.evaluate(q)
            reused = p and k in p["ids"]
            if name == "same":
                if reused and not p["truth"]:
                    raise ValueError("incorrect sign")
                results["confirmed" if reused else "missed"] += 1
            elif reused:
                raise ValueError("changed guard reused")
            else:
                results[name] += 1
            runs.append((k, q.key, state, digest(p)))
    return dict(counts=results, fingerprint=digest(runs))
