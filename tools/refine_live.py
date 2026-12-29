"""Re-rank only when a scoped historical alignment supplies a non-conflicting vote."""

import json
import argparse
from pathlib import Path
from tools.live_route import ROUTE, POLICY, route, digest, predict, group
from tools.live_results import best
from tools.train_exam_ranker import examples_before
from tools.run_transfer import save
from law_rag.reasoning.exam_parallels import HistoricalIndex


def align(batch, features, archive):
    examples = examples_before(archive, batch["year"], batch["rows"])
    if digest(examples) != features["training"]["digest"] or features["batch"] != digest(batch):
        raise ValueError("different historical training population")
    model = HistoricalIndex(examples)
    return [
        [model.lookup(c) for c in r[1:]] if rec["positive"] is not None else [None] * 4
        for r, rec in zip(batch["rows"], features["records"], strict=True)
    ]


def refine(old, record, logits, votes, prefer_history):
    if record["rule"] or record["conflict"] or not any(votes) or record["positive"] is None:
        return old
    if any(record["matches"]):
        return old
    scores = []
    sign = 1 if record["positive"] else -1
    for value, prior, eligible, vote in zip(
        logits, record["history"], record["eligible"], votes, strict=True
    ):
        base = prior if prefer_history else value
        delta = sign * 3 * vote["score"] if vote else 0
        scores.append(base + delta if eligible else float("-inf"))
    return best(scores)


def generate(batch, run, features, archive):
    policy = json.loads(POLICY.read_text())
    router = json.loads(ROUTE.read_text())
    if digest(policy) != router["policy"]:
        raise ValueError("different calibration")
    report = route(predict(batch, run, features, **policy["policy"]), features, router["groups"])
    matches = align(batch, features, archive)
    revised = []
    for initial, record, output, votes in zip(
        report["routed"], features["records"], run["records"], matches, strict=True
    ):
        previous = router["groups"][group(record)]["use_previous"]
        revised.append(refine(initial, record, output["logits"], votes, previous))
    return dict(report, router=digest(router), alignments=matches, revised=revised)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("batch", "run", "features", "archive", "output"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    save(
        a.output,
        generate(*(json.loads(x.read_text()) for x in (a.batch, a.run, a.features)), a.archive),
    )
