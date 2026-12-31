"""Compare against 268 and official keys only after both integrated years are frozen."""

import argparse
from pathlib import Path

from .run_integrated274 import YEARS, LOCK, read, checked, private, persist, code, digest
from .prepare_rebuttal import batch
from .score_contribution import key_marks
from .score_joint190 import summarize, delta, truth
from .audit274 import history, compare, counts


def validate(out):
    lock = read(LOCK)
    years = {str(y) for y in YEARS}
    if (
        read(out / "lock274") != lock
        or lock["version"] != 274
        or lock["role"] != "development"
        or YEARS != (2019, 2020)
        or lock["code"] != code()
        or set(lock["predictions"]) != years
        or set(lock["inputs"]) != years
    ):
        raise ValueError("unregistered input")
    runs = []
    for y in YEARS:
        r = checked(out / f"integrated{y}", lock["predictions"][str(y)])
        if r["year"] != y or r["batch"] != lock["inputs"][str(y)]["batch"]:
            raise ValueError("wrong cohort")
        runs.append(r)
    return runs


def score(folder, previous, out):
    private(out)
    runs = validate(out)
    rows = {s: [] for s in ("independent", "268", "274")}
    vectors = {s: {} for s in rows}
    years = {}
    gaps = []
    for run in runs:
        y = run["year"]
        old = history(previous, y)
        gaps.extend(compare(old, run))
        paper = batch(folder, y)
        if digest(paper) != run["batch"]:
            raise ValueError("wrong exam")
        keys = key_marks((folder / f"{y}.html").read_bytes(), len(paper["rows"]))
        result = {}
        for name in rows:
            records = run["records"] if name == "274" else old["records"][name]
            pairs = list(zip(paper["rows"], records, keys, strict=True))
            result[name] = summarize(pairs)
            rows[name].extend(pairs)
            for record in records:
                for c in record["checks"]:
                    if c["claim"] in vectors[name]:
                        raise ValueError("duplicate claim")
                    vectors[name][c["claim"]] = truth(c)
        years[str(y)] = result
    persist(out / "gaps274", gaps)
    return dict(
        lock=digest(read(LOCK)),
        overall={s: summarize(v) for s, v in rows.items()},
        years=years,
        gaps=counts(gaps),
        audit=digest(gaps),
        diagnostics={str(r["year"]): r["diagnostics"] for r in runs},
        transitions={s: delta(vectors[s], vectors["274"]) for s in ("independent", "268")},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "previous", "out"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = score(**vars(args))
    persist(args.out / "scores274", result)
    for stage, r in result["overall"].items():
        print(stage, r["answered"], r["correct"], r["confirmed"], r["agreement"]["incorrect"])
