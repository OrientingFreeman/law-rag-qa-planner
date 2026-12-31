"""Check all registered predictions before opening any scoring material."""

import argparse
from pathlib import Path

from .run_reuse250 import (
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
from .run_reuse250 import SUPPLEMENT, layout_for, truth
from .score_joint190 import summarize, vector, delta
from .prepare_rebuttal import batch
from .score_contribution import key_marks, implied_labels, agreement


def validated(out):
    lock = read(LOCK)
    if (
        lock != read(out / "lock250")
        or lock.get("role") != "development"
        or lock.get("version") != 250
        or lock.get("baseline") != digest(read(base.LOCK))
        or lock["code"] != code()
        or lock["supplement"] != SUPPLEMENT
        or tuple(prior.YEARS) != (2019, 2020)
        or set(lock["predictions"]) != {str(y) for y in prior.YEARS}
    ):
        raise ValueError("unregistered predictions")
    return [checked(out / f"reuse{y}", lock["predictions"][str(y)]) for y in prior.YEARS]


def retrieval(out, runs):
    from .score_passage232 import RELEVANCE, DATA

    combined = {}
    lock = read(LOCK)
    for r in runs:
        y = str(r["year"])
        ranks = checked(out / f"rank{y}", lock["rankings"][y])
        if ranks["batch"] != r["batch"] or combined.keys() & ranks["ranks"].keys():
            raise ValueError("duplicate or wrong ranking")
        combined.update(ranks["ranks"])
    labels = checked(DATA / "exam_passage232_relevance.json", RELEVANCE)
    if not labels.keys() <= combined.keys():
        raise ValueError("missing relevance query")
    return dict(
        queries=len(combined),
        references=len(labels),
        hits={
            arm: {
                str(n): sum(k in combined[i][arm][:n] for i, k in labels.items())
                for n in (1, 5, 20)
            }
            for arm in ("bm25", "dense", "hybrid", "legal", "fusion")
        },
    )


def added(rows):
    labels = []
    for (row, old, key), (_, new, _) in zip(rows["244"], rows["250"], strict=True):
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
    ranking = retrieval(out, runs)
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
        new_agreement=added(rows),
        retrieval=ranking,
        years=years,
        overall={s: summarize(r) for s, r in rows.items()},
        transitions={
            f"{a}-{b}": delta(vector(runs, a), vector(runs, b)) for a, b in (("244", "250"),)
        },
        diagnostics={str(r["year"]): r["diagnostics"] for r in runs},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    report = score(a.folder, a.out)
    persist(a.out / "scores250", report)
    print(report["overall"]["250"], report["transitions"])
