"""Preflight both hosted models and count unique requests before explicit paid execution."""

import argparse
import json
import os
from pathlib import Path
from law_rag.reasoning.exam_remote import ENV, Hosted
from tools.compare_exam import plan, experiment, index, digest, save
from tools.score_comparison import validated


def preflight(batch, ground, models):
    items = plan(batch, ground)
    return dict(
        batch=digest(batch),
        plan=digest(items),
        questions=len(items),
        calls_per_model=len(items) + sum(bool(h) for _, _, h in items),
        providers={
            p: dict(model=models.get(p), credential_present=bool(os.getenv(key, "").strip()))
            for p, key in ENV.items()
        },
    )


def compare(batch, ground, models, output, *, enabled=False, cap=None):
    info = preflight(batch, ground, models)
    if not enabled:
        return info
    if set(models) != set(ENV) or not all(models.values()):
        raise ValueError("both hosted model IDs required")
    if type(cap) != int or cap < len(models) * info["calls_per_model"]:
        raise ValueError("insufficient total call allowance")
    if output is None or output.exists():
        raise ValueError("provide new output directory")
    # Validate both configurations before the first billable call.
    clients = [Hosted(p, models[p], enabled=True) for p in ENV]
    output.mkdir(parents=True)
    runs = []
    for client in clients:
        run = experiment(batch, ground, client)
        save(output / (client.config["provider"] + ".json"), run)
        runs.append(run)
    lock = validated(batch, ground, runs)
    save(output / "lock.json", lock)
    return lock


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("batch", "bank", "cases", "supplement", "expansion"):
        p.add_argument(k, type=Path)
    p.add_argument("--date", required=True)
    p.add_argument("--openai-model")
    p.add_argument("--gemini-model")
    p.add_argument("--allow-remote", action="store_true")
    p.add_argument("--max-calls", type=int)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    models = dict(openai=a.openai_model, gemini=a.gemini_model)
    ground = index(a.bank, a.cases, a.supplement, a.date, a.expansion)
    try:
        result = compare(
            json.loads(a.batch.read_text()),
            ground,
            models,
            a.output,
            enabled=a.allow_remote,
            cap=a.max_calls,
        )
    except ValueError as e:
        p.error(str(e))
    print(json.dumps(result, indent=2))
