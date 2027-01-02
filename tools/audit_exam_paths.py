"""Measure public exam proof dependencies. Never export queries, answers or source text."""

import argparse
import ast
import json
import sys
from inspect import CO_NEWLOCALS
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path

from law_rag.reasoning import series
from law_rag.reasoning.exam_independent import truth
from .measure630 import (
    Reader,
    Rebuilt,
    public,
    Archive,
    Extension,
    base,
    select,
    pair,
    DATA,
)
from .measure624 import sources, checked, PIN, Unresolved
from .measure606 import inputs, digest, infer, score, diagnose

PACKAGE = Path(series.__file__).resolve().parent


@contextmanager
def profile():
    """CPython 3.12+, fresh CLI process. Ignore module bodies and synthetic frames."""
    m = sys.monitoring
    slot = m.PROFILER_ID
    called = defaultdict(set)

    def start(code, offset):
        if code.co_flags & CO_NEWLOCALS and not code.co_name.startswith("<"):
            path = Path(code.co_filename)
            if path.parent == PACKAGE:
                called[path.stem].add(code.co_qualname)
        return m.DISABLE

    m.use_tool_id(slot, "exam-audit")
    try:
        m.register_callback(slot, m.events.PY_START, start)
        m.set_events(slot, m.events.PY_START)
        yield called
    finally:
        m.set_events(slot, 0)
        m.register_callback(slot, m.events.PY_START, None)
        m.free_tool_id(slot)


def clones(paths):
    # Preserve literals, function names and annotations. Equality is not interchangeability.
    groups = defaultdict(list)
    for p in sorted(paths):
        for node in ast.walk(ast.parse(p.read_bytes())):
            if (
                isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and sum(1 for _ in ast.walk(node)) >= 100
            ):
                groups[ast.dump(node)].append(f"{p.stem}:{node.lineno}:{node.name}")
    return sorted(g for g in groups.values() if len({x.split(":")[0] for x in g}) > 1)


def rules():
    all_rules = series.Reader(None, 564).rules
    return dict(
        total=len(all_rules),
        strict=len(series.Reader(None, 564, True).rules),
        expires=Counter(r.end for r in all_rules),
        contexts=sum(len(getattr(m, "CASES", ())) for m in series.releases(564)),
    )


def extra_runs(reader, packets, docs, versions):
    extra = defaultdict(dict)
    for y, _, groups in packets:
        day = base.DAYS[y]
        db = Archive(docs, day)
        db.laws = select(versions, day)
        blank = {
            q.key: dict(primary=None, extra=None) for _, g in groups for _, _, q in g
        }
        stat, joined = pair(reader, groups, Rebuilt(db), db, blank)
        extra["statutes"][y] = stat
        extra["no_series"][y] = joined
        extra["series_only"][y] = (
            base.old.evaluate(groups, Extension(Unresolved(), db), blank),
            {},
        )
    return dict(extra)


def flatten(results):
    out = {}
    for y, (records, _) in results.items():
        for record in records:
            for c in record["checks"]:
                key = (y, c["claim"], c["query"])
                if key in out:
                    raise ValueError("duplicate claim")
                v = truth(c)
                if record["answer"] is not None and (
                    v is None or not c["proofs"] or c["review"]
                ):
                    raise ValueError("partial decision")
                out[key] = c
    return out


def delta(old, new):
    if old.keys() != new.keys():
        raise ValueError("changed population")
    change = Counter()
    for k in old:
        a, b = truth(old[k]), truth(new[k])
        if a is None:
            change["unresolved" if b is None else "gained"] += 1
        else:
            change["lost" if b is None else "kept" if b == a else "flipped"] += 1
    return change


def exhaustive(reader, packets):
    """Remove the top-20 cutoff without altering date, extraction or proof checks."""
    ranking = {}
    counts = {}
    for y, _, groups in packets:
        day = base.DAYS[y]
        eligible = [
            r for rules in reader.rules.values() for r in rules if reader.active(r, day)
        ]
        ranking[day] = sorted({r.key for r in eligible})
        counts[y] = dict(documents=len(ranking[day]), rules=len(eligible))
    original = reader.rank
    try:
        reader.rank = lambda q: list(ranking[q.day])
        return {y: infer(groups, reader) for y, _, groups in packets}, counts
    finally:
        reader.rank = original


def report(root, court):
    docs = checked(court, PIN)
    versions = sources(root)
    with profile() as seen:
        reader, packets = inputs(root, Reader, live=True)
        runs = {"direct": {y: infer(groups, reader) for y, _, groups in packets}}
        runs.update(public(reader, packets, docs, versions))
    expected = json.loads((DATA / "exam_auto630.json").read_bytes())
    if digest(runs) != expected["seal"]:
        raise ValueError("changed 630 prediction seal")
    runs.update(extra_runs(reader, packets, docs, versions))
    runs["all_eligible"], counts = exhaustive(reader, packets)
    seal = digest(runs)
    by_name = {name: flatten(v) for name, v in runs.items()}
    target = by_name["combined630"]
    scores = {name: score(root, packets, v) for name, v in runs.items()}
    if digest(runs) != seal or any(
        scores[k] != v for k, v in expected["paths"].items()
    ):
        raise ValueError("changed predictions or baseline")
    failed = {}
    methods = Counter()
    for y, _, groups in packets:
        records, logs = runs["direct"][y]
        failed[y] = ([], logs)
        for (_, g), row in zip(groups, records, strict=True):
            checks = []
            for (_, key, q), c in zip(g, row["checks"], strict=True):
                check = target[y, key, q.key]
                if truth(check) is None:
                    checks.append(c)
                else:
                    checks.append(dict(c, stop="already_decided"))
                    methods[tuple(sorted({p["method"] for p in check["proofs"]}))] += 1
            failed[y][0].append(dict(checks=checks))
    stops = diagnose(reader, failed, packets)["stops"]
    stops.pop("already_decided", None)
    paths = list(PACKAGE.glob("*.py"))
    return dict(
        seal=seal,
        baseline=expected["seal"],
        eligible=counts,
        removing_cutoff=delta(by_name["direct"], by_name["all_eligible"]),
        rules=rules(),
        methods={"+".join(k): v for k, v in methods.items()},
        court_stops_on_unresolved=stops,
        changes_to_combined={k: delta(v, target) for k, v in by_name.items()},
        scores={
            name: {
                y: [
                    s["confirmed"],
                    s["agreement"]["correct"],
                    s["answered"],
                    s["correct"],
                ]
                for y, s in annual.items()
            }
            for name, annual in scores.items()
        },
        observed={k: sorted(v) for k, v in seen.items()},
        unobserved=sorted({p.stem for p in paths} - seen.keys()),
        clones=clones(paths),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("court", type=Path)
    a = p.parse_args()
    print(
        json.dumps(
            report(a.root, a.court), sort_keys=True, indent=2, ensure_ascii=False
        )
    )
