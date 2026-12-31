"""Register development predictions and masked source checks before grading."""

import argparse
from hashlib import sha256
from pathlib import Path

from law_rag.reasoning.auto298_apply import Automatic, Index
from law_rag.reasoning.transfer292_engine import Transfer
from . import run_transfer292 as prior
from .run_transfer292 import (
    YEARS,
    DATA,
    base,
    core,
    extra,
    verified,
    private,
    persist,
    digest,
)
from .probes_auto298 import audit, exclusions, licensed

LOCK = DATA / "exam_auto298_lock.json"
NAMES = ("292", "298", "292_reduced", "298_reduced")
MASK = ("registered", "specialized")


def code():
    root = Path(__file__).resolve().parents[1]
    paths = [
        *(root / "law_rag/reasoning").glob("auto298_*.py"),
        *(root / "tools").glob("*auto298.py"),
    ]
    return digest(
        [prior.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in paths}]
    )


def evaluate(batch, index, primary, routes):
    outputs = {}
    for name in NAMES:
        mask = MASK if name.endswith("_reduced") else ()
        engine = (
            Automatic(index, mask)
            if name.startswith("298")
            else Transfer(index.book, mask)
        )
        outputs[name] = base.assemble(batch, engine, primary, routes)
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records={k: v["records"] for k, v in outputs.items()},
        audit=outputs["298"]["audit"],
        manifest=index.manifest,
        statuses=index.status,
        edges=index.graph.counts,
        documents=len(index.candidates),
        licensed=licensed(index),
    )


def run(
    folder,
    pool,
    inventory,
    links,
    court,
    supplement,
    source,
    forward,
    reverse,
    out,
    backwards=False,
):
    private(out)
    if YEARS != (2019, 2020):
        raise ValueError("development only")
    docs, _, history, cases, warnings, _ = core.src.materials(
        folder, pool, court, supplement, source
    )
    inputs, predictions, results = {}, {}, []
    for y in YEARS:
        batch, day = core.subjects(pool, y)
        keys = {q.key for q in core.tasks(batch)}
        book = core.Book(core.Timeline(docs, day, [], warnings), history)
        index = Index(book, reverse=backwards)
        primary, a = verified(forward, reverse, f"channels{y}", core.code(), day, keys)
        routes, b = verified(forward, reverse, f"routes{y}", extra.code(), day, keys)
        result = evaluate(batch, index, primary, routes)
        results.append(result)
        inputs[str(y)] = dict(batch=digest(batch), primary=a, routes=b)
        predictions[str(y)] = digest(result)
        persist(out / f"auto{y}", result)
        print(y, index.status, flush=True)
    # Diagnostics run after both exam years and cannot supply proof paths.
    excluded = exclusions(inventory, links, cases, results)
    diagnostics = audit(index, excluded)
    persist(out / "audit298", diagnostics)
    persist(
        out / "lock298",
        dict(
            version=298,
            role="development",
            code=code(),
            inputs=inputs,
            predictions=predictions,
            audit=digest(diagnostics),
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in (
        "folder",
        "pool",
        "inventory",
        "links",
        "court",
        "supplement",
        "source",
        "forward",
        "reverse",
        "out",
    ):
        p.add_argument(name, type=Path)
    p.add_argument("--backwards", action="store_true")
    run(**vars(p.parse_args()))
