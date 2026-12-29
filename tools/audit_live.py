"""Rebuild choices and retrieval from score traces without reloading weights or reading keys."""

import argparse
import json
from pathlib import Path
from tools.live_features import build, digest
from tools.review_live import candidates, index, choose
from tools.refine_live import generate
from tools.score_live import artifacts


def verify_reviews(batch, run, features, before, report, ground):
    expected = candidates(batch, run, features, before, ground)
    selected = list(before["revised"])
    for (i, hits, text), record in zip(expected, report["reviews"], strict=True):
        result = record["result"]
        if (
            record["question"] != i + 1
            or hits != record["evidence"]
            or result["prompt"] != digest(text)
        ):
            raise ValueError("retrieval or prompt drift")
        selected[i] = choose(
            selected[i],
            before["model"][i],
            before["previous"][i],
            features["records"][i]["eligible"],
            result["logits"],
        )
    if digest(dict(before, reviews=report["reviews"], grounded=selected)) != digest(report):
        raise ValueError("changed vote chain")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("folder", "batch", "bank", "cases", "supplement", "archive"):
        p.add_argument(arg, type=Path)
    p.add_argument("--date", required=True)
    a = p.parse_args()
    batch = json.loads(a.batch.read_text())
    data = artifacts(a.folder)
    f = build(batch, a.bank, a.cases, a.supplement, a.archive, a.date)
    if digest(f) != digest(data["features"]):
        raise ValueError("feature drift")
    run = data["inference"]
    before = generate(batch, run, f, a.archive)
    ground = index(a.bank, a.cases, a.supplement, a.date)
    verify_reviews(batch, run, f, before, data["report"], ground)
    print("PASS live audit", digest(data["report"]))


if __name__ == "__main__":
    main()
