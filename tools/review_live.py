"""Second local inference for disputed answers with matching authority passages."""

import argparse
import json
from pathlib import Path

from law_rag.reasoning.exam_live import probabilities
from law_rag.reasoning.exam_live_grounding import Grounding
from tools.live_exam import LocalModel, save
from tools.live_features import load, load_cases, Engine
from tools.live_results import best, digest, validate


def candidates(batch, run, features, report, ground):
    logits = validate(batch, run)
    if (
        report["model_run"] != digest(run)
        or report["features"] != digest(features)
        or features["batch"] != digest(batch)
        or ground.cutoff != features["date"]
    ):
        raise ValueError("review input mismatch")
    for i, (row, record, scores, votes) in enumerate(
        zip(batch["rows"], features["records"], logits, report["alignments"], strict=True)
    ):
        if (
            record["conflict"]
            or record["rule"]
            or record["positive"] is None
            or any(record["matches"])
            or any(votes)
        ):
            continue
        if report["previous"][i] == best(scores) and max(probabilities(scores)) >= 0.6:
            continue
        hits = ground.search(row)
        if hits:
            yield i, hits, ground.render(row, hits)


def choose(old, raw, prior, eligible, logits):
    probs = probabilities(logits)
    new = best(probs)
    if not new or not eligible[new - 1]:
        return old
    if max(probs) >= 0.65 or new in (raw, prior) and max(probs) >= 0.5:
        return new
    return old


def review(batch, run, features, report, ground, model):
    answers = list(report["revised"])
    audits = []
    for i, hits, text in candidates(batch, run, features, report, ground):
        result = model.infer(text)
        if result["prompt"] != digest(text):
            raise ValueError("evidence prompt mismatch")
        answers[i] = choose(
            answers[i],
            report["model"][i],
            report["previous"][i],
            features["records"][i]["eligible"],
            result["logits"],
        )
        audits.append(dict(question=i + 1, evidence=hits, result=result))
        print("Reviewed", len(audits), flush=True)
    return dict(report, grounded=answers, reviews=audits)


def corpus(bank, cases, supplement, day, expansion=None):
    docs = load(bank) | load_cases(cases) | load_cases(supplement, supplement=True)
    if expansion is not None:
        docs.update(load_cases(expansion, expansion=True))
    return Engine(docs, day)


def index(bank, cases, supplement, day, expansion=None):
    return Grounding(corpus(bank, cases, supplement, day, expansion))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in (
        "batch",
        "run",
        "features",
        "report",
        "bank",
        "cases",
        "supplement",
        "weights",
        "output",
    ):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    batch, run, features, report = [
        json.loads(x.read_text()) for x in (a.batch, a.run, a.features, a.report)
    ]
    ground = index(a.bank, a.cases, a.supplement, features["date"])
    save(
        a.output,
        review(batch, run, features, report, ground, LocalModel(a.weights, run["threads"])),
    )
