"""Run paired token tests on historical materials and synthetic controls only."""

import argparse
from pathlib import Path
from law_rag.reasoning.label_balance import decode, variants, probes
from .collect_isolation import run, read, digest
from .prepare_rebuttal import load_pool
from .run_proof175 import persist

MODELS = ("2b", "9b")


def examples(pool):
    for tag, selection in sorted(pool["panel"].items()):
        data = pool["claims"][selection["claim"]]
        unit = pool["cases"][selection["source"]]
        if unit["day"] > data["day"]:
            raise ValueError("future panel source")
        yield tag, selection["claim"], list(
            variants(tag, data["claim"], unit["body"], data["context"])
        )
    for tag, claim, body in probes():
        yield tag, None, list(variants(tag, claim, body))


def collect(pool, out, name, weights=None):
    if name not in MODELS:
        raise ValueError("unknown model")
    ck = out / "ck"
    if weights is not None:
        ck.mkdir(exist_ok=True, parents=True)
    items = list(examples(pool))
    jobs = [j for _, _, group in items for j in group]
    rows = iter(run(jobs, ck, name, weights, threads=2))
    results = []
    for tag, claim, group in items:
        readings = [next(rows) for j in group]
        if any((r["id"], r["arm"]) != (tag, str(i)) for i, r in enumerate(readings)):
            raise ValueError("misaligned order")
        predictions = decode([read(ck / r["pin"])["raw"]["logits"] for r in readings])
        results.append(dict(id=tag, claim=claim, **predictions))
    if next(rows, None) is not None:
        raise ValueError("unexpected readings")
    return dict(
        model=name,
        prompts=digest(jobs),
        outputs=results,
        checkpoints=digest([(r["pin"], r["checksum"]) for r in run(jobs, ck, name, threads=2)]),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("model", choices=MODELS)
    p.add_argument("--weights", type=Path)
    a = p.parse_args()
    persist(
        a.out / a.model, collect(load_pool(a.out), a.out, a.model, a.weights), a.weights is None
    )
