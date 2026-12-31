"""Freeze matched, forward/reverse, source-only runs. Never import the grader here."""

import argparse
from hashlib import sha256
from pathlib import Path
from law_rag.reasoning.transfer292_audit import ARMS, Ablation
from law_rag.reasoning.transfer292_engine import Transfer
from . import run_cases286 as prior
from .run_cases286 import (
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
from .probes_transfer292 import challenge

LOCK = DATA / "exam_transfer292_lock.json"
MASKS = {**ARMS, "no_specialists": ("registered", "specialized")}
NAMES = (
    "286",
    "292",
    "primary_only",
    *(f"{v}_without_{name}" for v in ("286", "292") for name in MASKS),
)


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("transfer292_*.py"),
        *(root / "tools").glob("*transfer292.py"),
    ]
    return digest(
        [prior.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}]
    )


def evaluate(batch, book, primary, routes):
    queries = core.tasks(batch)
    full = {}
    records = {}
    for v, engine in (("286", Ablation), ("292", Transfer)):
        app = engine(book)
        result = base.assemble(batch, app, primary, routes)
        variants = prior.challenge(app, queries)
        if variants != prior.challenge(app, reversed(queries)):
            raise ValueError("probe order dependence")
        full[v] = dict(result, variants=variants)
        records[v] = result["records"]
        for label, mask in MASKS.items():
            records[f"{v}_without_{label}"] = base.assemble(
                batch, engine(book, mask), primary, routes
            )["records"]
    records["primary_only"] = base.assemble(
        batch, Transfer(book, allow_note=False), primary, routes
    )["records"]
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records=records,
        replay=digest(full["286"]),
        audit=full["292"]["audit"],
        diagnostics=full["292"]["diagnostics"],
        controls=full["286"]["controls"],
        variants=full["292"]["variants"],
        probes=challenge(Transfer(book)),
    )


def run(folder, pool, court, supplement, source, forward, reverse, out):
    private(out)
    if YEARS != (2019, 2020):
        raise ValueError("development only")
    docs, _, history, _, warnings, _ = core.src.materials(
        folder, pool, court, supplement, source
    )
    inputs, predictions = {}, {}
    for y in YEARS:
        batch, day = core.subjects(pool, y)
        keys = {q.key for q in core.tasks(batch)}
        book = core.Book(core.Timeline(docs, day, [], warnings), history)
        primary, a = verified(forward, reverse, f"channels{y}", core.code(), day, keys)
        routes, b = verified(forward, reverse, f"routes{y}", extra.code(), day, keys)
        result = evaluate(batch, book, primary, routes)
        inputs[str(y)] = dict(batch=digest(batch), primary=a, routes=b)
        predictions[str(y)] = digest(result)
        persist(out / f"transfer{y}", result)
        print(y, result["diagnostics"], len(result["probes"]), flush=True)
    persist(
        out / "lock292",
        dict(
            version=292,
            role="development",
            code=code(),
            inputs=inputs,
            predictions=predictions,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in (
        "folder",
        "pool",
        "court",
        "supplement",
        "source",
        "forward",
        "reverse",
        "out",
    ):
        p.add_argument(name, type=Path)
    run(**vars(p.parse_args()))
