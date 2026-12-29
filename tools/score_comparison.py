"""Verify matching experiments before opening a previously released regression key."""

import argparse
import json
from pathlib import Path

from law_rag.reasoning.exam_metrics import check_run, summary, digest
from tools.compare_exam import plan, index, save
from tools.live_paper import LIVE
from tools.exam_independent import SPEC
from tools.score_autonomous import keys


def read(path):
    return json.loads(path.read_text())


def validated(batch, ground, runs):
    cohort = digest(batch)
    items = plan(batch, ground)
    seen = set()
    if not runs:
        raise ValueError("no experiments")
    for run in runs:
        check_run(run, cohort, ground.cutoff, items)
        identity = digest(run["config"])
        if identity in seen:
            raise ValueError("duplicate experiment")
        seen.add(identity)
    return dict(
        batch=cohort, date=ground.cutoff, plan=digest(items), runs=[digest(r) for r in runs]
    )


def score(batch, ground, runs, key_file, rates):
    lock = validated(batch, ground, runs)
    spec = next((s for s in (read(LIVE), read(SPEC)) if s["batch"] == lock["batch"]), None)
    if spec is None or spec["day"] != ground.cutoff:
        raise ValueError("unregistered regression paper")
    sheet = keys(key_file, spec["key"], "형사소송법", spec.get("grade", "7급"), spec["questions"])
    return (
        dict(
            **lock,
            grade=spec.get("grade", "7급"),
            rates=rates,
            results=[summary(run, sheet, rates) for run in runs],
        ),
        sheet,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("batch", "bank", "cases", "supplement", "output"):
        p.add_argument(arg, type=Path)
    p.add_argument("--date", required=True)
    p.add_argument("--key", type=Path)
    p.add_argument("--rates", type=Path)
    p.add_argument("--runs", nargs="+", type=Path, required=True)
    a = p.parse_args()
    batch = read(a.batch)
    ground = index(a.bank, a.cases, a.supplement, a.date)
    runs = [read(f) for f in a.runs]
    if not a.key:
        save(a.output, validated(batch, ground, runs))
        return
    rates = read(a.rates) if a.rates else {}
    report, _ = score(batch, ground, runs, a.key, rates)
    save(a.output, report)


if __name__ == "__main__":
    main()
