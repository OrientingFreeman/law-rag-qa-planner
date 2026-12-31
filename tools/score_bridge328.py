"""328. Require complete registered replays and aligned claims before opening keys."""

import argparse
from collections import Counter
from pathlib import Path
from .run_bridge328 import (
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
        or lock != core.read(out / "lock328")
        or lock["version"] != 328
        or lock["role"] != "development"
        or lock["prior"] != digest(old)
        or code() != lock["code"]
        or prior.code() != old["code"]
        or set(lock["predictions"]) != {"2019", "2020"}
    ):
        raise ValueError("unregistered run")
    runs = []
    for y in YEARS:
        r = core.checked(out / f"bridge{y}", lock["predictions"][str(y)])
        replay = core.checked(previous / f"syntax{y}", old["predictions"][str(y)])
        if (
            r["year"] != y
            or replay["year"] != y
            or r["batch"] != replay["batch"]
            or r["manifest"] != replay["manifest"]
            or set(r["records"]) != set(NAMES)
            or any(
                r["records"]["322" + s] != replay["records"]["322" + s]
                for s in ("", "_reduced")
            )
        ):
            raise ValueError("changed replay or omitted condition")
        for row, source, *checks in zip(
            r["rows"],
            replay["rows"],
            *(flatten(r["records"][k]) for k in NAMES),
            strict=True,
        ):
            if (
                row["baseline"] != source["reach"]
                or row["query"] != source["query"]
                or any(c["claim"] != row["claim"] for c in checks)
                or row["unresolved"] != (checks[1]["state"] not in DECIDED)
            ):
                raise ValueError("changed source cohort")
        runs.append(r)
    return runs


def report(runs):
    counts = {
        k: Counter()
        for k in (
            "reach",
            "review",
            "review_result",
            "new_proofs",
            "new_decisions",
            "lost",
            "flips",
        )
    }
    for r in runs:
        for row, full, limited, current, reduced in zip(
            r["rows"], *(flatten(r["records"][k]) for k in NAMES), strict=True
        ):
            counts["reach"][row["reach"]] += 1
            if row["detail"]:
                counts["review"][row["detail"]] += 1
                counts["review_result"][row["reach"]] += 1
            for arm, before, after in (
                ("full", full, current),
                ("reduced", limited, reduced),
            ):
                if any(p["method"] == "guarded_rule" for p in after["proofs"]):
                    counts["new_proofs"][arm] += 1
                a, b = before["state"], after["state"]
                if a not in DECIDED and b in DECIDED:
                    counts["new_decisions"][
                        arm + "_" + (row["detail"] or row["baseline"])
                    ] += 1
                elif a in DECIDED and b not in DECIDED:
                    counts["lost"][arm] += 1
                elif a in DECIDED and a != b:
                    counts["flips"][arm] += 1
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
            candidates=r["candidates"],
            holdings=r["holdings"],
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
            "328" + s: delta(vector(runs, "322" + s), vector(runs, "328" + s))
            for s in ("", "_reduced")
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "previous", "out"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = score(**vars(args))
    persist(args.out / "scores328", result)
    print(result["overall"], result["transitions"])
