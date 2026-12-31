"""Freeze the two source-only passes without consulting historical runs or keys."""

import argparse
from collections import Counter
from pathlib import Path
from hashlib import sha256

from . import collect274 as core, routes274 as extra
from .collect274 import YEARS, read, checked, private, persist, digest, assertions, layout_for
from .run_ground262 import DATA
from law_rag.reasoning.integrated274_proof import resolve
from law_rag.reasoning.integrated274_isolation import isolated, project
from law_rag.reasoning.trial268_review import assignment

LOCK = DATA / "exam_integrated274_lock.json"


def code():
    root = Path(__file__).resolve().parents[1]
    paths = [
        *(root / "law_rag/reasoning").glob("integrated274_*.py"),
        *(root / "tools").glob("*274.py"),
    ]
    return digest([extra.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in paths}])


def verified(forward, reverse, name, version, day, keys):
    a, b = forward / name, reverse / name
    if a.samefile(b):
        raise ValueError("require separate passes")
    packet = read(a)
    pin = digest(packet)
    checked(b, pin)
    if packet["code"] != version or packet["day"] != day or set(packet["answers"]) != keys:
        raise ValueError("wrong version, cutoff or coverage")
    return packet["answers"], pin


def assemble(batch, primary, routes):
    stream = iter(assertions(batch))
    records, audit = [], []
    stops = Counter()
    for row in batch["rows"]:
        raw = layout_for(row)
        layout, _ = assignment(row[0], raw)
        checks = []
        for label in layout.labels:
            k, data = next(stream)
            q = isolated(row[0], raw, data)
            check, log = resolve(q, primary[q.key], routes[q.key])
            checks.append(dict(check, claim=k, label=label))
            audit.append(dict(log, claim=k))
            stops[log["stop"]] += 1
        records.append(dict(checks=checks, answer=project(layout, checks)))
    if next(stream, None) is not None or len({v["claim"] for v in audit}) != len(audit):
        raise ValueError("invalid assertion stream")
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records=records,
        audit=audit,
        diagnostics=dict(
            stops=stops, isolated=len(audit), proof_removals=len(audit), permutations=len(records)
        ),
    )


def run(pool, forward, reverse, out):
    private(out)
    inputs, predictions = {}, {}
    for y in YEARS:
        batch, day = core.subjects(pool, y)
        keys = {q.key for q in core.tasks(batch)}
        primary, a = verified(forward, reverse, f"channels{y}", core.code(), day, keys)
        routes, b = verified(forward, reverse, f"routes{y}", extra.code(), day, keys)
        result = assemble(batch, primary, routes)
        inputs[str(y)] = dict(batch=digest(batch), primary=a, routes=b)
        predictions[str(y)] = digest(result)
        persist(out / f"integrated{y}", result)
    persist(
        out / "lock274",
        dict(version=274, role="development", code=code(), inputs=inputs, predictions=predictions),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("pool", "forward", "reverse", "out"):
        p.add_argument(name, type=Path)
    run(**vars(p.parse_args()))
