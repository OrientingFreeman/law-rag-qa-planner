"""Answer an unlabelled four-choice paper with the pinned local LLM and prior sources."""

import argparse
import json
from pathlib import Path

from tools.live_exam import inputs, run, save, LocalModel
from tools.live_features import build
from tools.live_route import group, ROUTE
from tools.refine_live import generate
from tools.review_live import review, index


def decisions(report, features):
    groups = json.loads(ROUTE.read_text())["groups"]
    result = []
    for i, (rec, old, choice, votes) in enumerate(
        zip(
            features["records"],
            report["routed"],
            report.get("grounded", report["revised"]),
            report["alignments"],
            strict=True,
        ),
        1,
    ):
        if rec["conflict"] or choice is None:
            source = "abstained"
        elif rec["rule"]:
            source = "rule"
        elif report["revised"][i - 1] != choice:
            source = "grounded_estimate"
        elif old != choice and any(votes):
            source = "parallel_estimate"
        elif groups[group(rec)]["use_previous"] and report["previous"][i - 1] == choice:
            source = "historical_estimate"
        else:
            source = "model_estimate"
        if (
            source == "abstained"
            and choice is not None
            or rec["rule"]
            and not rec["conflict"]
            and choice != rec["rule"]
        ):
            raise ValueError("illegal override")
        result.append(dict(question=i, choice=choice, source=source, review_required=True))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("batch", "weights", "bank", "cases", "supplement", "archive", "output"):
        p.add_argument(arg, type=Path)
    p.add_argument("--date", required=True)
    p.add_argument("--threads", type=int, default=8)
    a = p.parse_args()
    batch = json.loads(a.batch.read_text())
    inputs(batch)
    a.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    features = build(batch, a.bank, a.cases, a.supplement, a.archive, a.date)
    save(a.output / "features.json", features)
    model = LocalModel(a.weights, a.threads)
    inference = run(batch, model, a.threads)
    save(a.output / "inference.json", inference)
    report = generate(batch, inference, features, a.archive)
    ground = index(a.bank, a.cases, a.supplement, a.date)
    report = review(batch, inference, features, report, ground, model)
    save(a.output / "report.json", report)
    save(a.output / "decisions.json", decisions(report, features))


if __name__ == "__main__":
    main()
