"""Check all registered predictions before opening any scoring material."""

import argparse
from collections import Counter
from pathlib import Path

from .run_joint190 import (
    LOCK,
    STAGES,
    code,
    checked,
    digest,
    prior,
    read,
    persist,
    truth,
    layout_for,
)
from .prepare_rebuttal import batch
from .score_contribution import agreement, implied_labels, key_marks, totals


def validated(out):
    lock = read(LOCK)
    if (
        lock != read(out / "lock190")
        or lock["code"] != code()
        or set(lock["predictions"]) != {str(y) for y in prior.YEARS}
    ):
        raise ValueError("unregistered predictions")
    return [checked(out / f"joint{y}", lock["predictions"][str(y)]) for y in prior.YEARS]


def summarize(rows):
    answers = []
    labels = []
    missing = Counter()
    conflicts = 0
    for row, rec, key in rows:
        lay = layout_for(row)
        answers.append(rec["answer"])
        missing[str(sum(truth(c) is None for c in rec["checks"]))] += 1
        for raw, tag, c, gold in zip(
            lay.claims, lay.labels, rec["checks"], implied_labels(row, lay, key), strict=True
        ):
            if c["label"] != tag or c["claim"] != digest([row[0], tag, raw]):
                raise ValueError("misaligned proof")
            labels.append((truth(c), gold))
            conflicts += c["state"] == "CONFLICT"
    result = totals(answers, [k for _, _, k in rows])
    result.pop("passed")
    return dict(
        **result,
        claims=len(labels),
        confirmed=sum(x is not None for x, _ in labels),
        agreement=agreement(labels),
        unresolved_per_question=dict(missing),
        conflicts=conflicts,
    )


def vector(runs, s):
    return {
        c["claim"]: truth(c)
        for run in runs
        for rec in run["records"][str(s)]
        for c in rec["checks"]
    }


def delta(a, b):
    if a.keys() != b.keys():
        raise ValueError("different cohorts")
    return dict(
        added=sum(a[k] is None and b[k] is not None for k in a),
        lost=sum(a[k] is not None and b[k] is None for k in a),
        reversed=sum(a[k] is not None and b[k] is not None and a[k] != b[k] for k in a),
        shared=sum(a[k] is not None and a[k] == b[k] for k in a),
    )


def score(folder, out):
    runs = validated(out)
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
        years=years,
        overall={s: summarize(r) for s, r in rows.items()},
        transitions={
            f"{a}-{b}": delta(vector(runs, a), vector(runs, b))
            for a, b in ((175, 186), (175, 187), (187, 188), (188, 189), (189, 190), (175, 190))
        },
        diagnostics={str(r["year"]): r["diagnostics"] for r in runs},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    report = score(a.folder, a.out)
    persist(a.out / "scores190", report)
    print(report["overall"]["190"], report["transitions"])
