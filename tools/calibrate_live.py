"""Choose two global weights on the disclosed 7급 calibration paper only."""

import argparse
import json
from pathlib import Path
from tools.live_results import digest, predict, validate, totals
from tools.exam_independent import SPEC
from tools.score_autonomous import LOCK, keys
from tools.run_transfer import save

GRID = ((0.0, 0.0), (0.0, 1.0), (0.5, 0.0), (0.5, 1.0), (1.0, 0.0), (1.0, 1.0))
POLICY = SPEC.with_name("exam_live_policy.json")


def select(batch, run, features, sheet):
    # No question-specific thresholds. Prefer smaller adjustments for ties.
    scores = []
    for h, c in GRID:
        result = predict(batch, run, features, h, c)
        hits = totals(result["hybrid"], sheet)["correct"]
        scores.append(dict(history=h, contrast=c, correct=hits))
    chosen = max(scores, key=lambda r: (r["correct"], -r["history"] - r["contrast"]))
    return dict(
        batch=digest(batch),
        run=digest(run),
        features=digest(features),
        scores=scores,
        model=totals(result["model"], sheet),
        previous=totals(result["previous"], sheet),
        policy={k: chosen[k] for k in ("history", "contrast")},
    )


def calibrate(batch, run, features, path):
    spec = json.loads(SPEC.read_text())
    if digest(batch) != spec["batch"] or features["prior"] != json.loads(LOCK.read_text())["test"]:
        raise ValueError("use the prior grade-seven calibration cohort")
    validate(batch, run)
    if features["batch"] != digest(batch):
        raise ValueError("wrong feature batch")
    sheet = keys(path, spec["key"], "형사소송법", "7급", spec["questions"])
    return select(batch, run, features, sheet)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("batch", "run", "features", "calibration_sheet", "output"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    result = calibrate(
        *(json.loads(x.read_text()) for x in (a.batch, a.run, a.features)), a.calibration_sheet
    )
    save(a.output, result)
    print(json.dumps(result, indent=2))
