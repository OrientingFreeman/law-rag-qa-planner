"""348. Require complete registered replays and aligned claims before opening keys."""

import argparse
from collections import Counter
from pathlib import Path
from .run_span348 import (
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
from .prepare_span348 import PIN


def validate(previous, out):
    lock, old = core.read(LOCK), core.read(prior.LOCK)
    if (
        YEARS != (2019, 2020)
        or lock != core.read(out / "lock348")
        or lock["version"] != 348
        or lock["applications"] != PIN
        or lock["role"] != "development"
        or lock["prior"] != digest(old)
        or code() != lock["code"]
        or prior.code() != old["code"]
        or set(lock["predictions"]) != {"2019", "2020"}
    ):
        raise ValueError("unregistered run")
    runs = []
    for y in YEARS:
        r = core.checked(out / f"span{y}", lock["predictions"][str(y)])
        replay = core.checked(previous / f"join{y}", old["predictions"][str(y)])
        if (
            r["year"] != y
            or replay["year"] != y
            or r["index"] != replay["index"]
            or r["batch"] != replay["batch"]
            or r["manifest"] != replay["manifest"]
            or set(r["records"]) != set(NAMES)
            or any(
                r["records"]["344" + s] != replay["records"]["344" + s]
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
                row["baseline"] != digest(source)
                or row["rank"] != source["rank"]
                or row["linked"] != source["linked"]
                or row["wide"] != source["wide"]
                or (row["audit"] is not None)
                != bool(
                    source["cohort"] in ("partial", "all_retrieved")
                    and not source["licences"]
                )
                or row["cohort"]
                != (source["cohort"] if not source["licences"] else None)
                or row["query"] != source["query"]
                or any(c["claim"] != row["claim"] for c in checks)
            ):
                raise ValueError("changed source cohort")
        runs.append(r)
    return runs


def report(runs):
    counts = {
        k: Counter()
        for k in (
            "licences",
            "controls",
            "gain",
            "review_gain",
            "unresolved",
            "lost",
            "flips",
        )
    }
    coverage = {k: Counter() for k in ("complete", "inside", "outside")}
    differences, roles, states, failed = Counter(), Counter(), Counter(), Counter()
    for r in runs:
        for row, full, limited, current, reduced in zip(
            r["rows"], *(flatten(r["records"][k]) for k in NAMES), strict=True
        ):
            if a := row["audit"]:
                group = coverage[a["group"]]
                group["total"] += 1
                group["all_found"] += int(a["new"] == 0)
                group["newly_decided"] += int(
                    reduced["state"] in DECIDED and limited["state"] not in DECIDED
                )
                for k in ("old", "new", "recovered", "lost"):
                    group[k] += a[k]
                states.update(a["states"])
                differences.update(
                    {k for span in a["spans"] for k in span.get("differences", [])}
                )
                roles.update({span["role"] for span in a["spans"]})
            for c in row["controls"]:
                counts["controls"][c["kind"]] += 1
                if not c["ok"]:
                    failed[c["kind"]] += 1
            counts["licences"].update(row["licences"])
            if row["cohort"]:
                k = row["cohort"]
                counts["review_gain" if reduced["state"] in DECIDED else "unresolved"][
                    k
                ] += 1
            for arm, before, after in (
                ("full", full, current),
                ("reduced", limited, reduced),
            ):
                a, b = before["state"], after["state"]
                if a not in DECIDED and b in DECIDED:
                    counts["gain"][arm] += 1
                elif a in DECIDED and b not in DECIDED:
                    counts["lost"][arm] += 1
                elif a in DECIDED and a != b:
                    counts["flips"][arm] += 1
    return dict(
        counts,
        coverage=coverage,
        failed_controls=failed,
        source_status=states,
        differences=differences,
        roles=roles,
    )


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
            passages=r["passages"],
            catalog=r["catalog"],
            additional=r["additional"],
            archive=r["archive"],
            index=r["index"],
        )
    return dict(
        lock=digest(core.read(LOCK)),
        years=years,
        indices=indices,
        diagnostics=report(runs),
        overall={n: summarize(pairs) for n, pairs in combined.items()},
        transitions={
            "348" + s: delta(vector(runs, "344" + s), vector(runs, "348" + s))
            for s in ("", "_reduced")
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "previous", "out"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = score(**vars(args))
    persist(args.out / "scores348", result)
    print(result["overall"], result["transitions"])
