"""Replay direct logits and evaluate changed prompts only. No access to exam keys."""

import argparse
import json
from collections import Counter
from pathlib import Path
from law_rag.reasoning.exam_live import LocalModel, digest, probabilities
from law_rag.reasoning.exam_verification import assess, decide
from tools.compare_exam import plan, index, save
from tools.live_results import validate, best


def prediction(batch, direct, ground, model=None, *, replay=None):
    scores = validate(batch, direct)
    items = plan(batch, ground)
    if replay is not None and len(replay["records"]) != len(items):
        raise ValueError("wrong number of predictions")
    records = []
    for i, (row, (_, text, hits), raw) in enumerate(zip(batch["rows"], items, scores, strict=True)):
        review = assess(row, ground.engine, hits)
        result = None
        if hits:
            if replay is not None:
                result = replay["records"][i]["inference"]
            else:
                result = model.infer(text)
            if (
                not isinstance(result, dict)
                or set(result) != {"prompt", "tokens", "logits"}
                or result["prompt"] != digest(text)
                or type(result["tokens"]) != int
                or not 0 < result["tokens"] < 3072
                or any(type(v) not in (int, float) for v in result["logits"])
            ):
                raise ValueError("invalid grounded inference")
            probabilities(result["logits"])
        choice = best(result["logits"] if hits else raw)
        records.append(
            dict(
                direct=best(raw),
                rag=choice,
                integrated=decide(review, choice),
                review=review,
                evidence=hits,
                inference=result,
            )
        )
        if replay is None:
            print(f"{i+1}/{len(items)}", flush=True)
    run = dict(
        batch=digest(batch),
        date=ground.cutoff,
        direct_run=digest(direct),
        plan=digest(items),
        weights=direct["weights"],
        runtime=direct["runtime"],
        threads=direct["threads"],
        records=records,
    )
    if replay is not None and digest(run) != digest(replay):
        raise ValueError("prediction audit failed")
    return run


MODES = ("direct", "rag", "integrated")


def lock(run):
    records = run["records"]
    checks = [c for r in records for c in r["review"]["checks"]]
    return dict(
        batch=run["batch"],
        date=run["date"],
        run=digest(run),
        plan=run["plan"],
        direct_run=run["direct_run"],
        weights=run["weights"],
        runtime=run["runtime"],
        threads=run["threads"],
        primary="integrated",
        questions=len(records),
        retrieved=sum(bool(r["evidence"]) for r in records),
        layouts=dict(Counter(r["review"]["kind"] for r in records)),
        checked=len(checks),
        supported=sum(c["truth"] is True for c in checks),
        contradicted=sum(c["truth"] is False for c in checks),
        conflicts=sum(r["review"]["conflict"] for r in records),
        rule_choices=sum(r["review"]["rule_choice"] is not None for r in records),
        predictions={k: digest([r[k] for r in records]) for k in MODES},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("batch", "direct", "bank", "cases", "supplement", "expansion", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("--date", required=True)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--weights", type=Path)
    mode.add_argument("--replay", type=Path)
    a = p.parse_args()
    if a.output.exists():
        raise FileExistsError(a.output)
    batch = json.loads(a.batch.read_text())
    direct = json.loads(a.direct.read_text())
    g = index(a.bank, a.cases, a.supplement, a.date, a.expansion)
    if a.replay:
        run = prediction(batch, direct, g, replay=json.loads(a.replay.read_text()))
        save(a.output, lock(run))
    else:
        validate(batch, direct)
        model = LocalModel(a.weights, direct["threads"])
        save(a.output, prediction(batch, direct, g, model))
