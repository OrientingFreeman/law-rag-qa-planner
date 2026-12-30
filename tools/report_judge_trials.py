"""Aggregate private CPU trials. Do not publish prompt-level votes or timings."""

from pathlib import Path
import argparse

from .run_reasoning import read, save
from law_rag.reasoning.exam_trial_models import MODELS
from law_rag.reasoning.exam_trial_metrics import summary
from law_rag.reasoning.exam_judge_trials import TEST, FIT, DEMOS, digest


def report(folder):
    models = {}
    for name in MODELS:
        r = read(folder / ("trials-" + name))
        if r["config"]["name"] != name or r["config"]["threads"] != 8:
            raise ValueError("unexpected CPU trial")
        models[name] = summary(r)
    return dict(
        role="synthetic_comparison",
        sample=digest([DEMOS, FIT, TEST]),
        calibration_pairs=len(FIT),
        test_pairs=len(TEST),
        models=models,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    a = parser.parse_args()
    r = report(a.folder)
    output = a.folder / "comparison"
    if output.exists():
        if read(output) != r:
            raise ValueError("changed comparison")
    else:
        save(output, r)
    print(r)
