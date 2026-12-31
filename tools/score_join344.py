"""344. Require complete registered replays and aligned claims before opening keys."""

import argparse
from collections import Counter
from pathlib import Path
from .run_join344 import (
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
from law_rag.reasoning.join344_exposure import audit
from law_rag.reasoning.link334_audit import sources


def validate(previous, out):
    lock, old = core.read(LOCK), core.read(prior.LOCK)
    if (
        YEARS != (2019, 2020)
        or lock != core.read(out / "lock344")
        or lock["version"] != 344
        or lock["role"] != "development"
        or lock["prior"] != digest(old)
        or code() != lock["code"]
        or prior.code() != old["code"]
        or set(lock["predictions"]) != {"2019", "2020"}
    ):
        raise ValueError("unregistered run")
    runs = []
    for y in YEARS:
        r = core.checked(out / f"join{y}", lock["predictions"][str(y)])
        replay = core.checked(previous / f"scope{y}", old["predictions"][str(y)])
        if (
            r["year"] != y
            or replay["year"] != y
            or r["index"] != replay["index"]
            or r["batch"] != replay["batch"]
            or r["manifest"] != replay["manifest"]
            or set(r["records"]) != set(NAMES)
            or any(
                r["records"]["338" + s] != replay["records"]["338" + s]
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
                or (row["audit"] is not None)
                != bool(source["audit"] and source["audit"]["state"] == "partial")
                or row["cohort"]
                != (
                    source["audit"]["state"]
                    if source["audit"] and not source["licences"]
                    else None
                )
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
    coverage = Counter()
    kinds = Counter()
    for r in runs:
        for row, full, limited, current, reduced in zip(
            r["rows"], *(flatten(r["records"][k]) for k in NAMES), strict=True
        ):
            if gap := row["audit"]:
                kinds[gap["kind"]] += 1
                coverage["missing"] += gap["missing"]
                coverage["outside"] += gap["outside"]
                coverage["unavailable"] += int(bool(gap["outside"]))
                for k in ("wide", "linked"):
                    coverage[k] += gap[k]
                    coverage[k + "_complete"] += int(gap[k] == gap["missing"])
                coverage["only_linked"] += int(
                    gap["wide"] < gap["missing"] == gap["linked"]
                )
                coverage["only_wide"] += int(
                    gap["linked"] < gap["missing"] == gap["wide"]
                )
            counts["licences"].update(row["licences"])
            counts["controls"].update(k for k, _ in row["controls"])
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
    return dict(counts, coverage=coverage, missing_types=kinds)


def inventory(exam, run):
    items = []
    for q, c in zip(core.tasks(exam), flatten(run["records"]["338"]), strict=True):
        refs = sources(c)
        items.append(
            dict(
                text=q.text,
                exposed=True,
                cases=[k for k in refs if k.startswith("p")],
                families=sorted(
                    {k.rsplit(".", 1)[0] for k in refs if not k.startswith("p")}
                ),
            )
        )
    return dict(role="development", source=str(run["year"]), day=q.day, claims=items)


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
    overlap = audit(*(inventory(e, r) for e, r in zip(exams, runs, strict=True)))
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
            index=r["index"],
        )
    return dict(
        lock=digest(core.read(LOCK)),
        development_overlap=overlap,
        years=years,
        indices=indices,
        diagnostics=report(runs),
        overall={n: summarize(pairs) for n, pairs in combined.items()},
        transitions={
            "344" + s: delta(vector(runs, "338" + s), vector(runs, "344" + s))
            for s in ("", "_reduced")
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "previous", "out"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = score(**vars(args))
    persist(args.out / "scores344", result)
    print(result["overall"], result["transitions"])
