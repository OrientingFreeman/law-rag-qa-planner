"""286. Freeze development case proofs and variant outcomes before comparing or grading."""

import argparse
from hashlib import sha256
from pathlib import Path

from . import run_rules280 as base
from .run_rules280 import (
    YEARS,
    DATA,
    core,
    extra,
    private,
    persist,
    digest,
    verified,
    read,
    checked,
)
from .probes_cases286 import challenge
from law_rag.reasoning.cases286_engine import Cases

LOCK = DATA / "exam_cases286_lock.json"


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("cases286_*.py"),
        *(root / "tools").glob("*cases286.py"),
    ]
    return digest([base.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def run(folder, pool, court, supplement, source, forward, reverse, out):
    private(out)
    docs, _, history, _, warnings, _ = core.src.materials(folder, pool, court, supplement, source)
    inputs, predictions = {}, {}
    for y in YEARS:
        batch, day = core.subjects(pool, y)
        queries = core.tasks(batch)
        keys = {q.key for q in queries}
        app = Cases(core.Book(core.Timeline(docs, day, [], warnings), history))
        primary, a = verified(forward, reverse, f"channels{y}", core.code(), day, keys)
        routes, b = verified(forward, reverse, f"routes{y}", extra.code(), day, keys)
        result = base.assemble(batch, app, primary, routes)
        variants = challenge(app, queries)
        if variants != challenge(app, reversed(queries)):
            raise ValueError("probe order dependence")
        result["variants"] = variants
        inputs[str(y)] = dict(batch=digest(batch), primary=a, routes=b)
        predictions[str(y)] = digest(result)
        persist(out / f"cases{y}", result)
        print(y, result["diagnostics"], len(variants), flush=True)
    persist(
        out / "lock286",
        dict(version=286, role="development", code=code(), inputs=inputs, predictions=predictions),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool", "court", "supplement", "source", "forward", "reverse", "out"):
        p.add_argument(name, type=Path)
    run(**vars(p.parse_args()))
