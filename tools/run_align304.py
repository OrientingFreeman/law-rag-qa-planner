"""304. Freeze all exam paths and masked probes without loading any answer key."""

import argparse
from pathlib import Path
from hashlib import sha256
from . import run_auto298 as prior
from .run_auto298 import (
    YEARS,
    DATA,
    core,
    extra,
    verified,
    private,
    persist,
    digest,
    base,
    MASK,
)
from .probes_auto298 import exclusions, audit
from .probes_align304 import masked, challenges
from law_rag.reasoning.auto298_apply import Index, Automatic
from law_rag.reasoning.align304_apply import Aligned

LOCK = DATA / "exam_align304_lock.json"
NAMES = ("298", "304", "298_reduced", "304_reduced")


def code():
    root = Path(__file__).resolve().parents[1]
    paths = [
        *(root / "law_rag/reasoning").glob("align304_*.py"),
        *(root / "tools").glob("*align304.py"),
    ]
    return digest(
        [prior.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in paths}]
    )


def evaluate(batch, index, primary, routes, backwards):
    old = prior.evaluate(batch, index, primary, routes)
    current = Aligned(index, reverse=backwards)
    runs = {}
    for suffix, mask in (("", ()), ("_reduced", MASK)):
        runs["304" + suffix] = base.assemble(
            batch, Automatic(current, mask), primary, routes
        )
    result = dict(
        year=batch["year"],
        batch=digest(batch),
        replay=digest(old),
        records={
            **{k: old["records"][k] for k in ("298", "298_reduced")},
            **{k: v["records"] for k, v in runs.items()},
        },
        audit=runs["304"]["audit"],
        manifest=current.manifest,
        statuses=current.status,
        layouts=current.layouts,
        transitions=current.transitions,
        additions=current.additions,
        challenges=challenges(current),
    )
    return result, old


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
    inputs, predictions, history_runs, results = {}, {}, [], []
    frozen = core.read(prior.LOCK)
    for y in YEARS:
        batch, day = core.subjects(pool, y)
        keys = {q.key for q in core.tasks(batch)}
        book = core.Book(core.Timeline(docs, day, [], warnings), history)
        index = Index(book, reverse=backwards)
        primary, a = verified(forward, reverse, f"channels{y}", core.code(), day, keys)
        routes, b = verified(forward, reverse, f"routes{y}", extra.code(), day, keys)
        result, old = evaluate(batch, index, primary, routes, backwards)
        if result["replay"] != frozen["predictions"][str(y)]:
            raise ValueError("changed 298 baseline")
        history_runs.append(old)
        results.append(result)
        inputs[str(y)] = dict(batch=digest(batch), primary=a, routes=b)
        predictions[str(y)] = digest(result)
        persist(out / f"align{y}", result)
        print(y, result["statuses"], result["challenges"], flush=True)
    known = exclusions(inventory, links, cases, history_runs)
    original = audit(index, known)
    if digest(original) != frozen["audit"]:
        raise ValueError("changed 298 sample")
    excluded = exclusions(inventory, links, cases, history_runs + results)
    diagnostics = masked(book, excluded, original)
    print({k: len(v) for k, v in diagnostics.items()}, flush=True)
    persist(out / "audit304", diagnostics)
    persist(
        out / "lock304",
        dict(
            version=304,
            role="development",
            code=code(),
            inputs=inputs,
            predictions=predictions,
            audit=digest(diagnostics),
            excluded=digest(sorted(excluded)),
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
