"""Rebuild all decisions and probes from evidence, without reading the key or previous verdicts."""

from collections import Counter
from pathlib import Path
import argparse
from hashlib import sha256
from . import run_integrated274 as base
from .run_integrated274 import (
    YEARS,
    DATA,
    core,
    extra,
    assertions,
    assignment,
    layout_for,
    project,
    isolated,
    verified,
    private,
    persist,
    digest,
    read,
    checked,
)
from .probes_rules280 import challenge
from law_rag.reasoning.rules280_apply import Application

LOCK = DATA / "exam_rules280_lock.json"


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("rules280_*.py"),
        *(root / "tools").glob("*rules280.py"),
    ]
    return digest([base.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def assemble(batch, app, primary, routes):
    queries = core.tasks(batch)
    decisions = {q.key: app.decide(q, primary[q.key], routes[q.key]) for q in reversed(queries)}
    stream = iter(assertions(batch))
    records, audit = [], []
    for row in batch["rows"]:
        raw = layout_for(row)
        layout, _ = assignment(row[0], raw)
        checks = []
        for label in layout.labels:
            k, data = next(stream)
            q = isolated(row[0], raw, data)
            c, log = app.decide(q, primary[q.key], routes[q.key])
            if (c, log) != decisions[q.key]:
                raise ValueError("order-dependent inference")
            checks.append(dict(c, claim=k, label=label))
            audit.append(dict(log, claim=k))
        records.append(dict(checks=checks, answer=project(layout, checks)))
    if next(stream, None) is not None or len({a["claim"] for a in audit}) != len(queries):
        raise ValueError("changed assertion coverage")
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records=records,
        audit=audit,
        diagnostics=Counter(a["diagnosis"] for a in audit),
        controls=challenge(app),
    )


def run(folder, pool, court, supplement, source, forward, reverse, out):
    private(out)
    docs, _, history, _, warnings, _ = core.src.materials(folder, pool, court, supplement, source)
    inputs, predictions = {}, {}
    for y in YEARS:
        batch, day = core.subjects(pool, y)
        keys = {q.key for q in core.tasks(batch)}
        app = Application(core.Book(core.Timeline(docs, day, [], warnings), history))
        primary, a = verified(forward, reverse, f"channels{y}", core.code(), day, keys)
        routes, b = verified(forward, reverse, f"routes{y}", extra.code(), day, keys)
        result = assemble(batch, app, primary, routes)
        inputs[str(y)] = dict(batch=digest(batch), primary=a, routes=b)
        predictions[str(y)] = digest(result)
        persist(out / f"rules{y}", result)
        print(y, result["diagnostics"], flush=True)
    persist(
        out / "lock280",
        dict(version=280, role="development", code=code(), inputs=inputs, predictions=predictions),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool", "court", "supplement", "source", "forward", "reverse", "out"):
        p.add_argument(name, type=Path)
    run(**vars(p.parse_args()))
