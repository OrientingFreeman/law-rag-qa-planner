"""Check all registered predictions before opening any scoring material."""

import argparse
from pathlib import Path

from .run_ground262 import (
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
from .run_ground262 import SUPPLEMENT, layout_for, truth
from collections import Counter, defaultdict
from .pairs_semantics256 import cases
from .prepare_ground262 import PINS
from .score_joint190 import summarize, vector, delta
from .prepare_rebuttal import batch
from .score_contribution import key_marks, implied_labels, agreement


def validated(out):
    lock = read(LOCK)
    if (
        lock != read(out / "lock262")
        or lock.get("role") != "development"
        or lock.get("version") != 262
        or lock.get("baseline") != digest(read(base.LOCK))
        or lock["code"] != code()
        or lock["supplement"] != SUPPLEMENT
        or lock["decisions"] != PINS
        or tuple(prior.YEARS) != (2019, 2020)
        or set(lock["predictions"]) != {str(y) for y in prior.YEARS}
    ):
        raise ValueError("unregistered predictions")
    return [checked(out / f"ground{y}", lock["predictions"][str(y)]) for y in prior.YEARS]


def applications(data, outputs):
    eligible = {
        k: v
        for k, v in data.items()
        if v[0] == "evaluation" and v[2] not in ("condition", "exception")
    }
    if outputs.keys() != eligible.keys():
        raise ValueError("incomplete application cohort")
    groups = defaultdict(Counter)
    for k, (_, source, kind, _, text, target) in eligible.items():
        decision = outputs[k]
        value = decision["value"]
        if (
            decision["query"] != digest(text)
            or (value is None) != (not decision["citations"])
            or (value is not None and type(value) != bool)
        ):
            raise ValueError("detached application")
        want = {"neutral": None, "entailment": True, "contradiction": False}[target]
        if want is None:
            status = "safe_hold" if value is None else "unsupported"
        elif value is None:
            status = "unresolved"
        elif source not in decision["citations"]:
            status = "different_source"
        else:
            status = "correct" if value is want else "reversed"
        for key in ("all", kind):
            groups[key]["count"] += 1
            groups[key][status] += 1
    return dict(groups)


def contrast(folder, out):
    lock = read(LOCK)
    outputs = checked(out / "application", lock["application"])
    data = cases(folder)
    if digest(data) != read(base.LOCK)["pairs"]:
        raise ValueError("changed targets")
    return applications(data, outputs)


def added(rows):
    labels = []
    for (row, old, key), (_, new, _) in zip(rows["256"], rows["262"], strict=True):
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
            f"{a}-{b}": delta(vector(runs, a), vector(runs, b)) for a, b in (("256", "262"),)
        },
        diagnostics={str(r["year"]): r["diagnostics"] for r in runs},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    report = score(a.folder, a.out)
    persist(a.out / "scores262", report)
    print(report["overall"]["262"], report["transitions"])
