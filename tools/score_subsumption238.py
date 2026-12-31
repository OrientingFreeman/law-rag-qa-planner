"""Check all registered predictions before opening any scoring material."""

import argparse
from pathlib import Path

from .run_subsumption238 import (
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
from .run_subsumption238 import ARMS, DATA, layout_for, truth
from .score_joint190 import summarize, vector, delta
from .prepare_rebuttal import batch
from .score_contribution import key_marks, implied_labels, agreement


def validated(out):
    lock = read(LOCK)
    if (
        lock != read(out / "lock238")
        or lock.get("role") != "development"
        or lock.get("version") != 238
        or lock.get("baseline") != digest(read(base.LOCK))
        or lock["code"] != code()
        or set(lock["predictions"]) != {str(y) for y in prior.YEARS}
    ):
        raise ValueError("unregistered predictions")
    return [checked(out / f"subsumption{y}", lock["predictions"][str(y)]) for y in prior.YEARS]


RELEVANCE = "21cc2e4dc00ec478de81958911c499e4307b2b1ff74f33a776ac125c05dcd203"


def retrieval(runs, out):
    labels = checked(DATA / "exam_passage232_relevance.json", RELEVANCE)
    lock = read(LOCK)
    by_text = {}
    for run in runs:
        y = str(run["year"])
        data = checked(out / f"search{y}", lock["searches"][y])
        for result in data["results"].values():
            identity = result["query"]["identity"]
            if identity in by_text:
                raise ValueError("duplicate proposition")
            by_text[identity] = result["ranks"]
    if not labels.keys() <= by_text.keys():
        raise ValueError("incomplete reference set")
    hits = {
        arm: {str(n): sum(k in by_text[i][arm][:n] for i, k in labels.items()) for n in (1, 5, 20)}
        for arm in ARMS
    }
    return dict(searched=len(by_text), references=len(labels), hits=hits)


def added(rows):
    labels = []
    for (row, old, key), (_, new, _) in zip(rows["232"], rows["238"], strict=True):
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
    metrics = retrieval(runs, out)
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
        retrieval=metrics,
        new_agreement=added(rows),
        years=years,
        overall={s: summarize(r) for s, r in rows.items()},
        transitions={
            f"{a}-{b}": delta(vector(runs, a), vector(runs, b))
            for a, b in (
                ("232", "hybrid"),
                ("232", "bm25"),
                ("232", "238"),
                ("hybrid", "238"),
                ("bm25", "238"),
            )
        },
        diagnostics={str(r["year"]): r["diagnostics"] for r in runs},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    report = score(a.folder, a.out)
    persist(a.out / "scores238", report)
    print(report["overall"]["238"], report["transitions"])
