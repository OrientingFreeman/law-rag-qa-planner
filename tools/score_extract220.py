"""Only score outputs committed to the development lock."""

import argparse
from collections import Counter
from pathlib import Path
from .run_extract220 import (
    LOCK,
    ROLES,
    ROLE_PIN,
    STAGES,
    old,
    code,
    checked,
    digest,
    prior,
    read,
    persist,
    tasks,
    extract,
    config,
    VARIANTS,
)
from .score_joint190 import summarize, vector, delta
from .prepare_rebuttal import batch
from .score_contribution import key_marks
from law_rag.reasoning.extract_schema import validate, CONTROLS, parts, LABELS


def validated(out):
    lock = read(LOCK)
    if (
        lock != read(out / "lock220")
        or lock["role"] != "development"
        or lock["version"] != 220
        or lock["labels"] != ROLE_PIN
        or lock["baseline"] != digest(read(old.LOCK))
        or lock["code"] != code()
        or lock["models"] != {s: config(s) for s in VARIANTS}
        or set(lock["predictions"]) != {str(y) for y in prior.YEARS}
    ):
        raise ValueError("unregistered predictions")
    plan = checked(out / "plan", lock["plan"])
    records = checked(out / "extractions", lock["extractions"])
    if digest(extract(plan, out)) != lock["extractions"]:
        raise ValueError("raw output drift")
    runs = [checked(out / f"extract{y}", lock["predictions"][str(y)]) for y in prior.YEARS]
    return plan, records["records"], runs


def role_scores(plan, docs, labels):
    queue = tasks(plan)
    if set(labels) != {k for k, (kind, _) in queue.items() if kind != "control"}:
        raise ValueError("different calibration set")
    gold = {**labels, **{digest(t): list(r) for t, r in CONTROLS}}
    report = {}
    for s in STAGES:
        stats = {kind: Counter() for kind in ("control", "claim", "holding")}
        for k, (kind, text) in queue.items():
            want = gold[k]
            got = validate(text, kind, docs[s][k])
            if len(want) != len(parts(text)) or any(
                type(i) != int or not 0 <= i < len(LABELS) for i in want
            ):
                raise ValueError("bad calibration vector")
            group = stats[kind]
            group.update(
                inputs=1,
                exact=int(got == want),
                clauses=len(want),
                mixed=want.count(0),
                unknown=got.count(0),
            )
            for x, y in zip(got, want, strict=True):
                group["correct"] += x == y
                group["known_correct"] += y != 0 and x == y
                group["spurious_effect"] += x == 2 and y not in (0, 2)
                group["missed_effect"] += y == 2 and x != 2
        report[s] = stats
    return report


def score(folder, out):
    plan, docs, runs = validated(out)
    labels = checked(ROLES, ROLE_PIN)
    roles = role_scores(plan, docs, labels)
    rows = {s: [] for s in STAGES}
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
        labels=digest(labels),
        roles=roles,
        inventory=plan["stats"],
        years=years,
        overall={s: summarize(r) for s, r in rows.items()},
        transitions={s: delta(vector(runs, "215"), vector(runs, s)) for s in VARIANTS},
        diagnostics={str(r["year"]): r["diagnostics"] for r in runs},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    report = score(a.folder, a.out)
    persist(a.out / "scores220", report)
    print(report["overall"]["215"], report["transitions"], report["roles"])
