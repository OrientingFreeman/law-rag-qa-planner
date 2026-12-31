"""Check all registered predictions before opening any scoring material."""

import argparse
from pathlib import Path

from .run_semantics256 import (
    LOCK,
    base,
    STAGES,
    code,
    checked,
    digest,
    prior,
    read,
    persist,
)
from .run_semantics256 import SUPPLEMENT, layout_for, truth
from collections import Counter, defaultdict
from .pairs_semantics256 import cases
from .score_joint190 import summarize, vector, delta
from .prepare_rebuttal import batch
from .score_contribution import key_marks, implied_labels, agreement


def validated(out):
    lock = read(LOCK)
    if (
        lock != read(out / "lock256")
        or lock.get("role") != "development"
        or lock.get("version") != 256
        or lock.get("baseline") != digest(read(base.LOCK))
        or lock["code"] != code()
        or lock["supplement"] != SUPPLEMENT
        or tuple(prior.YEARS) != (2019, 2020)
        or set(lock["predictions"]) != {str(y) for y in prior.YEARS}
    ):
        raise ValueError("unregistered predictions")
    return [checked(out / f"semantic{y}", lock["predictions"][str(y)]) for y in prior.YEARS]


def compare_pairs(data, results):
    if data.keys() != results.keys():
        raise ValueError("incomplete pair predictions")
    groups = defaultdict(lambda: defaultdict(Counter))
    for k, (split, _, kind, p, h, target) in data.items():
        if k != digest([p, h]) or set(results[k]) != {"atom", "klue", "structured"}:
            raise ValueError("detached pair")
        for engine, value in results[k].items():
            if value not in ("entailment", "contradiction", "neutral", "conditional"):
                raise ValueError("invalid relation")
            mapped = "neutral" if value == "conditional" else value
            for name in (kind, "all"):
                counts = groups[split][name]
                counts[engine] += int(mapped == target)
                counts[engine + "_unsafe"] += int(target == "neutral" and mapped != "neutral")
                counts[engine + "_reversal"] += int(
                    target != "neutral" and mapped not in (target, "neutral")
                )
                if engine == "structured":
                    counts["pairs"] += 1
                    counts["conditional"] += int(value == "conditional")
    return {s: dict(v) for s, v in groups.items()}


def contrast(folder, out):
    lock = read(LOCK)
    outputs = checked(out / "matrix", lock["matrix"])
    checked(out / "klue", lock["klue"])
    data = cases(folder)
    if digest(data) != lock["pairs"]:
        raise ValueError("changed pair targets")
    return compare_pairs(data, outputs)


def added(rows):
    labels = []
    for (row, old, key), (_, new, _) in zip(rows["250"], rows["256"], strict=True):
        layout = layout_for(row)
        for a, b, g in zip(
            old["checks"], new["checks"], implied_labels(row, layout, key), strict=True
        ):
            if truth(a) is not None and a != b:
                raise ValueError("changed prior result")
            if truth(a) is None and truth(b) is not None:
                labels.append((truth(b), g))
    return agreement(labels)


def score(folder, out):
    runs = validated(out)
    comparison = contrast(folder, out)
    rows = {str(s): [] for s in STAGES}
    years = {}
    for run in runs:
        y = run["year"]
        exam = batch(folder, y)
        if digest(exam) != run["batch"]:
            raise ValueError("different exam")
        keys = key_marks((folder / f"{y}.html").read_bytes(), len(exam["rows"]))
        year = {}
        for s, records in run["records"].items():
            pairs = list(zip(exam["rows"], records, keys, strict=True))
            year[s] = summarize(pairs)
            rows[s].extend(pairs)
        years[str(y)] = year
    return dict(
        lock=digest(read(LOCK)),
        new_agreement=added(rows),
        contrast=comparison,
        years=years,
        overall={s: summarize(r) for s, r in rows.items()},
        transitions={
            f"{a}-{b}": delta(vector(runs, a), vector(runs, b)) for a, b in (("250", "256"),)
        },
        diagnostics={str(r["year"]): r["diagnostics"] for r in runs},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    report = score(a.folder, a.out)
    persist(a.out / "scores256", report)
    print(report["overall"]["256"], report["transitions"])
