"""Check all registered predictions before opening any scoring material."""

import argparse
from pathlib import Path

from .run_structure226 import (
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
from .prepare_structure226 import load
from .score_joint190 import summarize, vector, delta
from .prepare_rebuttal import batch
from .score_contribution import key_marks


def validated(out):
    lock = read(LOCK)
    if (
        lock != read(out / "lock226")
        or lock.get("role") != "development"
        or lock.get("version") != 226
        or lock["supplements"] != digest(load(out))
        or lock.get("baseline") != digest(read(base.LOCK))
        or lock["code"] != code()
        or set(lock["predictions"]) != {str(y) for y in prior.YEARS}
    ):
        raise ValueError("unregistered predictions")
    return [checked(out / f"structure{y}", lock["predictions"][str(y)]) for y in prior.YEARS]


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
            for a, b in (*zip(STAGES, STAGES[1:]), ("220", "226"))
        },
        diagnostics={str(r["year"]): r["diagnostics"] for r in runs},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    report = score(a.folder, a.out)
    persist(a.out / "scores226", report)
    print(report["overall"]["226"], report["transitions"])
