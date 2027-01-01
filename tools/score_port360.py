"""360. Grade only registered diagnostic replays, keeping abstentions in the denominator."""

import argparse
from collections import Counter
from pathlib import Path
from .freeze_port360 import (
    ARMS,
    DAYS,
    LOCK,
    code,
    core,
    digest,
    projection_groups,
    persist,
    private,
    source,
)
from .prepare_trial354 import paper
from .score_cite310 import batch, key_marks, delta, vector
from .score_contribution import agreement
from .live_results import totals
from law_rag.reasoning.exam_independent import truth
from law_rag.reasoning.exam_diagnostics import implied_labels


def registered(out):
    lock = core.read(LOCK)
    if (
        lock != core.read(out / "lock360")
        or lock["version"] != 360
        or lock["role"] != "diagnostic"
        or lock["prior"] != digest(core.read(source.previous.LOCK))
        or lock["code"] != code()
        or set(lock["predictions"]) != set(map(str, DAYS))
    ):
        raise ValueError("unregistered trial")
    runs = []
    for y, day in DAYS.items():
        r = core.checked(out / f"port{y}", lock["predictions"][str(y)])
        if (
            r["code"] != code()
            or r["year"] != y
            or r["edition"]["day"] != day
            or set(r["records"]) != set(ARMS)
        ):
            raise ValueError("wrong comparison")
        runs.append(r)
    return runs


def summarize(rows, groups, records, keys):
    labels = []
    answers = []
    missing = Counter()
    stops = Counter()
    conflicts = 0
    for row, (task, group), rec, key in zip(rows, groups, records, keys, strict=True):
        if rec["kind"] != task.kind or rec["answer"] != source.base.project(
            task.layout, rec["checks"]
        ):
            raise ValueError("invalid projection")
        answers.append(rec["answer"])
        expected = implied_labels(row, task.layout, key)
        unresolved = 0
        for (label, k, q), c, gold in zip(group, rec["checks"], expected, strict=True):
            if (label, k, q.key) != (c["label"], c["claim"], c["query"]):
                raise ValueError("changed claim or context")
            labels.append((truth(c), gold))
            unresolved += truth(c) is None
            conflicts += c["state"] == "CONFLICT"
            stops[c["stop"]] += 1
        missing[str(unresolved)] += 1
    result = totals(answers, keys)
    result.pop("passed")
    return dict(
        **result,
        claims=len(labels),
        confirmed=sum(t is not None for t, _ in labels),
        agreement=agreement(labels),
        unresolved_per_question=missing,
        conflicts=conflicts,
        stops=stops,
    )


def score(folder, root, out, external):
    runs = registered(out)
    metrics = {}
    transitions = {}
    for run in runs:
        y = run["year"]
        if y == source.YEAR:
            raw = external.read_bytes()
            rows = paper(raw)
        else:
            rows = batch(folder, y)["rows"]
            raw = (folder / f"{y}.html").read_bytes()
            old = core.checked(
                root / "forward" / f"trial{y}",
                core.read(source.previous.LOCK)["predictions"][str(y)],
            )
            transitions[str(y)] = {
                a: delta(vector([old], a), vector([run], a)) for a in ARMS
            }
        if digest(rows) != run["paper"]:
            raise ValueError("changed rows")
        groups = list(projection_groups(rows, DAYS[y]))
        keys = key_marks(raw, len(rows))
        metrics[str(y)] = {
            name: summarize(rows, groups, run["records"][name], keys) for name in ARMS
        }
    return dict(
        lock=digest(core.read(LOCK)),
        years=metrics,
        transitions=transitions,
        editions={str(r["year"]): r["edition"] for r in runs},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("folder", "root", "out", "external"):
        p.add_argument(n, type=Path)
    a = p.parse_args()
    private(a.out)
    persist(a.out / "scores360", score(**vars(a)))
