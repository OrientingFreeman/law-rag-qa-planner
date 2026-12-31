"""Verify every arm and the historical replay before opening either year's key."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from law_rag.reasoning.integrated274_core import Query
from .run_transfer292 import (
    YEARS,
    NAMES,
    LOCK,
    code,
    prior,
    core,
    digest,
    persist,
    private,
)
from .run_cases286 import read, checked
from .score_cases286 import grade_variants, controls
from .score_joint190 import batch, key_marks, summarize, vector, delta
from .probes_transfer292 import examples


def validate(out):
    lock, previous = read(LOCK), read(prior.LOCK)
    if (
        YEARS != (2019, 2020)
        or lock != read(out / "lock292")
        or lock["version"] != 292
        or lock["role"] != "development"
        or lock["code"] != code()
        or previous["code"] != prior.code()
        or lock["inputs"] != previous["inputs"]
        or set(lock["predictions"]) != {"2019", "2020"}
    ):
        raise ValueError("unregistered run")
    runs = []
    for y in YEARS:
        run = checked(out / f"transfer{y}", lock["predictions"][str(y)])
        if (
            run["year"] != y
            or run["batch"] != lock["inputs"][str(y)]["batch"]
            or set(run["records"]) != set(NAMES)
            or run["replay"] != previous["predictions"][str(y)]
        ):
            raise ValueError("changed comparison or missing arm")
        runs.append(run)
    return runs


def probes(day, outputs):
    totals = defaultdict(Counter)
    seen = set()
    for group, text, context, expected in examples():
        key = Query(text, day, context).key
        if key in seen or outputs[key]["group"] != group:
            raise ValueError("duplicate or moved control")
        seen.add(key)
        value = outputs[key]["value"]
        totals[group]["pass" if value is expected else "fail"] += 1
    if seen != set(outputs):
        raise ValueError("wrong probe count")
    return dict(totals)


def variants(run):
    # Stage 288 now supplies the entire excluded set for "only". This
    # supersedes one legacy abstention expectation, before reading any key.
    scope = [p for p in run["variants"].values() if p["group"] == "ellipsis_guard"]
    other = {k: p for k, p in run["variants"].items() if p["group"] != "ellipsis_guard"}
    totals = grade_variants(dict(run, records=run["records"]["292"], variants=other))
    for p in scope:
        totals.setdefault("exclusive_scope", Counter())[
            "pass" if p["value"] is False else "fail"
        ] += 1
    return totals


def metrics(pairs):
    s = summarize(pairs)
    return {
        k: s[k]
        for k in (
            "correct",
            "answered",
            "confirmed",
            "questions",
            "percent",
            "conflicts",
        )
    }


def score(folder, out):
    private(out)
    runs = validate(out)
    rows = {k: [] for k in NAMES}
    years, checks = {}, {}
    for run in runs:
        y = run["year"]
        exam = batch(folder, y)
        if digest(exam) != run["batch"]:
            raise ValueError("different exam")
        day = core.validate(exam)
        checks[str(y)] = dict(
            legacy=controls(day, run["controls"]),
            variants=variants(run),
            probes=probes(day, run["probes"]),
        )
        keys = key_marks((folder / f"{y}.html").read_bytes(), len(exam["rows"]))
        years[str(y)] = {}
        for name in NAMES:
            pairs = list(zip(exam["rows"], run["records"][name], keys, strict=True))
            years[str(y)][name] = metrics(pairs)
            rows[name].extend(pairs)
    overall = {
        k: (summarize(pairs) if k in ("286", "292") else metrics(pairs))
        for k, pairs in rows.items()
    }
    changes = delta(vector(runs, "286"), vector(runs, "292"))
    ablations = {}
    for name in NAMES:
        if "_without_" in name:
            original = name.split("_", 1)[0]
            ablations[name] = delta(vector(runs, original), vector(runs, name))
    return dict(
        ablations=ablations,
        lock=digest(read(LOCK)),
        years=years,
        overall=overall,
        transitions=changes,
        checks=checks,
        diagnostics={str(r["year"]): r["diagnostics"] for r in runs},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "out"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = score(args.folder, args.out)
    persist(args.out / "scores292", result)
    print(result["overall"]["292"], result["transitions"], result["checks"])
