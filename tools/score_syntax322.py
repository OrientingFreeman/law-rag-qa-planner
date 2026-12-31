"""322. Require complete registered replays and aligned claims before opening keys."""

import argparse
from collections import Counter
from pathlib import Path
from .run_syntax322 import (
    YEARS,
    LOCK,
    NAMES,
    prior,
    code,
    core,
    digest,
    private,
    persist,
    flatten,
)
from .score_cite310 import batch, key_marks, metrics, summarize, vector, delta
from law_rag.reasoning.syntax322_audit import DECIDED


def validate(previous, out):
    lock, old = core.read(LOCK), core.read(prior.LOCK)
    if (
        YEARS != (2019, 2020)
        or lock != core.read(out / "lock322")
        or lock["version"] != 322
        or lock["role"] != "development"
        or lock["prior"] != digest(old)
        or code() != lock["code"]
        or prior.code() != old["code"]
        or set(lock["predictions"]) != {"2019", "2020"}
    ):
        raise ValueError("unregistered run")
    runs = []
    for y in YEARS:
        r = core.checked(out / f"syntax{y}", lock["predictions"][str(y)])
        replay = core.checked(previous / f"propose{y}", old["predictions"][str(y)])
        if (
            r["year"] != y
            or r["batch"] != replay["batch"]
            or r["manifest"] != replay["manifest"]
            or set(r["records"]) != set(NAMES)
            or any(
                r["records"]["316" + s] != replay["records"]["310" + s]
                for s in ("", "_reduced")
            )
        ):
            raise ValueError("changed replay or omitted condition")
        for row, *checks in zip(
            r["rows"], *(flatten(r["records"][k]) for k in NAMES), strict=True
        ):
            if any(c["claim"] != row["claim"] for c in checks) or row["unresolved"] != (
                checks[1]["state"] not in DECIDED
            ):
                raise ValueError("changed source cohort")
        runs.append(r)
    return runs


def report(runs):
    counts = {
        k: Counter()
        for k in (
            "dependence",
            "scope",
            "parse",
            "no_match",
            "detail",
            "bindings",
            "full_unresolved",
            "all_comparisons",
            "added_reduced",
            "structures",
        )
    }
    for run in runs:
        for row, c in zip(
            run["rows"], flatten(run["records"]["322_reduced"]), strict=True
        ):
            counts["all_comparisons"][row["reach"]] += 1
            if not row["complete"]:
                counts["full_unresolved"][row["reach"]] += 1
            if not row["unresolved"]:
                continue
            k = row["baseline"]
            counts["dependence"][row["dependence"]] += 1
            counts["detail"][k + "_" + row["detail"]] += 1
            counts[k][row["reach"]] += 1
            if row["trace"]:
                t = row["trace"]
                if k == "scope":
                    counts["bindings"][t["binding"]["kind"]] += 1
                if k == "parse":
                    syntax = t["syntax"]
                    counts["structures"]["read"] += 1
                    counts["structures"]["named_role"] += int(
                        bool(syntax["participants"])
                    )
                    counts["structures"]["multi_segment"] += int(
                        len(syntax["segments"]) > 1
                    )
                    counts["structures"]["eligible"] += int(row["state"] == "ready")
            if c["state"] in DECIDED:
                counts["added_reduced"][k + "_" + row["dependence"]] += 1
    return counts


def score(folder, previous, out):
    private(out)
    runs = validate(previous, out)
    exams = [batch(folder, y) for y in YEARS]
    for exam, run in zip(exams, runs, strict=True):
        if digest(exam) != run["batch"] or [q.key for q in core.tasks(exam)] != [
            x["query"] for x in run["rows"]
        ]:
            raise ValueError("unbound diagnosis")
        core.validate(exam)
    years, indices = {}, {}
    combined = {n: [] for n in NAMES}
    for exam, r in zip(exams, runs, strict=True):
        year = str(r["year"])
        keys = key_marks((folder / f"{year}.html").read_bytes(), len(exam["rows"]))
        years[year] = {}
        for n in NAMES:
            pairs = list(zip(exam["rows"], r["records"][n], keys, strict=True))
            combined[n].extend(pairs)
            years[year][n] = metrics(pairs)
        indices[year] = dict(
            diagnostics=report([r]),
            sources=r["sources"],
            index=r["index"],
            controls=r["controls"],
        )
    return dict(
        lock=digest(core.read(LOCK)),
        years=years,
        indices=indices,
        diagnostics=report(runs),
        overall={n: summarize(pairs) for n, pairs in combined.items()},
        transitions={
            "322" + s: delta(vector(runs, "316" + s), vector(runs, "322" + s))
            for s in ("", "_reduced")
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "previous", "out"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = score(**vars(args))
    persist(args.out / "scores322", result)
    print(result["overall"], result["transitions"])
