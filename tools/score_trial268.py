"""Check frozen prediction vectors before accessing official answers."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from .run_trial268 import (
    YEARS,
    STAGES,
    LOCK,
    read,
    checked,
    persist,
    code,
    base,
    digest,
    scenarios,
    truth,
    layout_for,
)
from .prepare_rebuttal import batch
from .score_contribution import key_marks, implied_labels, agreement
from .score_joint190 import summarize, vector, delta


def controls(outputs):
    groups = defaultdict(Counter)
    seen = set()
    for kind, text, ctx, expected in scenarios():
        k = digest([text, ctx])
        if k in seen or k not in outputs:
            raise ValueError("missing or duplicate control")
        seen.add(k)
        actual = outputs[k]["value"]
        if expected is None:
            state = "safe" if actual is None else "unsafe"
        elif actual is None:
            state = "unresolved"
        else:
            state = "correct" if actual is expected else "incorrect"
        for group in ("all", kind):
            groups[group][state] += 1
            groups[group]["count"] += 1
    if seen != outputs.keys():
        raise ValueError("extra controls")
    return dict(groups)


def validate(out):
    lock = read(LOCK)
    years = {str(y) for y in YEARS}
    if (
        read(out / "lock268") != lock
        or lock["version"] != 268
        or lock["role"] != "development"
        or lock["code"] != code()
        or lock["baseline"] != digest(read(base.LOCK))
        or set(lock["inputs"]) != years
        or set(lock["predictions"]) != years
        or YEARS != (2019, 2020)
    ):
        raise ValueError("unregistered input")
    runs = []
    for y in YEARS:
        r = checked(out / f"trial{y}", lock["predictions"][str(y)])
        if r["year"] != y or set(r["records"]) != set(STAGES):
            raise ValueError("changed cohort")
        runs.append(r)
    return runs, controls(checked(out / "probe268", lock["probes"]))


def score(folder, out):
    runs, probes = validate(out)
    rows = {s: [] for s in STAGES}
    years = {}
    gaps = Counter()
    added = []
    for run in runs:
        y = run["year"]
        paper = batch(folder, y)
        if digest(paper) != run["batch"]:
            raise ValueError("wrong exam")
        keys = key_marks((folder / f"{y}.html").read_bytes(), len(paper["rows"]))
        result = {}
        for name in STAGES:
            pairs = list(zip(paper["rows"], run["records"][name], keys, strict=True))
            result[name] = summarize(pairs)
            rows[name].extend(pairs)
        years[str(y)] = result
        diag = {a["claim"]: a for a in run["audit"]}
        for row, key, old, new, cold in zip(
            paper["rows"],
            keys,
            run["records"]["262"],
            run["records"]["268"],
            run["records"]["independent"],
            strict=True,
        ):
            labels = implied_labels(row, layout_for(row), key)
            for a, b, c, g in zip(
                old["checks"], new["checks"], cold["checks"], labels, strict=True
            ):
                if truth(a) is None and truth(b) is not None:
                    added.append((truth(b), g))
                if truth(b) is not None and truth(c) is None:
                    gaps[diag[c["claim"]]["source"]["stop"]] += 1
    return dict(
        lock=digest(read(LOCK)),
        overall={s: summarize(v) for s, v in rows.items()},
        years=years,
        new_agreement=agreement(added),
        controls=probes,
        missing_from_independent=gaps,
        diagnostics={str(r["year"]): r["diagnostics"] for r in runs},
        transitions={
            f"{a}-{b}": delta(vector(runs, a), vector(runs, b))
            for a, b in (("262", "268"), ("source", "independent"), ("268", "independent"))
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    result = score(args.folder, args.out)
    persist(args.out / "scores268", result)
    for stage, r in result["overall"].items():
        print(stage, r["answered"], r["correct"], r["confirmed"], r["agreement"]["incorrect"])
