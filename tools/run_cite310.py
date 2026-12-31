"""310. Freeze all exam paths and masked probes without loading any answer key."""

import argparse
from pathlib import Path
from hashlib import sha256
from . import run_align304 as prior
from .prepare_structure226 import load
from .probes_cite310 import audit_links
from law_rag.reasoning.cite310_index import Linked
from law_rag.reasoning.cite310_laws import editions, library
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

LOCK = DATA / "exam_cite310_lock.json"
NAMES = ("304", "310", "304_reduced", "310_reduced")


def code():
    root = Path(__file__).resolve().parents[1]
    paths = [
        *(root / "law_rag/reasoning").glob("cite310_*.py"),
        *(root / "tools").glob("*cite310.py"),
    ]
    return digest(
        [prior.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in paths}]
    )


def evaluate(batch, index, primary, routes, backwards, law_book):
    replay, legacy = prior.evaluate(batch, index, primary, routes, backwards)
    baseline = Aligned(index, reverse=backwards)
    if replay["manifest"] != baseline.manifest:
        raise ValueError("changed baseline index")
    current = Linked(index, baseline, law_book)
    outputs = {}
    for suffix, mask in (("", ()), ("_reduced", MASK)):
        outputs["310" + suffix] = base.assemble(
            batch, Automatic(current, mask), primary, routes
        )
    result = dict(
        year=batch["year"],
        batch=digest(batch),
        replay=digest(replay),
        records={
            **{k: replay["records"][k] for k in ("304", "304_reduced")},
            **{k: v["records"] for k, v in outputs.items()},
        },
        audit=outputs["310"]["audit"],
        manifest=current.manifest,
        statuses=current.status,
        breakdown=current.breakdown,
        links=audit_links(current),
        additions=baseline.additions,
        challenges=challenges(current),
        editions={k: len(v) for k, v in law_book.items()},
    )
    return result, replay, legacy


def run(
    folder,
    pool,
    inventory,
    links,
    court,
    supplement,
    source,
    statute,
    forward,
    reverse,
    out,
    backwards=False,
):
    private(out)
    if YEARS != (2019, 2020):
        raise ValueError("development only")
    docs, laws, history, cases, warnings, _ = core.src.materials(
        folder, pool, court, supplement, source
    )
    supplement_laws = load(statute)
    inputs, predictions, history_runs, results = {}, {}, [], []
    frozen = core.read(prior.LOCK)
    for y in YEARS:
        batch, day = core.subjects(pool, y)
        keys = {q.key for q in core.tasks(batch)}
        book = core.Book(core.Timeline(docs, day, [], warnings), history)
        index = Index(book, reverse=backwards)
        primary, a = verified(forward, reverse, f"channels{y}", core.code(), day, keys)
        routes, b = verified(forward, reverse, f"routes{y}", extra.code(), day, keys)
        law_book = library(editions(history, laws, supplement_laws), day)
        result, baseline, old = evaluate(
            batch, index, primary, routes, backwards, law_book
        )
        if result["replay"] != frozen["predictions"][str(y)]:
            raise ValueError("changed 304 baseline")
        history_runs.append(old)
        results.append(baseline)
        inputs[str(y)] = dict(batch=digest(batch), primary=a, routes=b)
        predictions[str(y)] = digest(result)
        persist(out / f"cite{y}", result)
        print(y, result["statuses"], result["challenges"], flush=True)
    known = exclusions(inventory, links, cases, history_runs)
    original = audit(index, known)
    if digest(original) != core.read(prior.prior.LOCK)["audit"]:
        raise ValueError("changed 298 sample")
    excluded = exclusions(inventory, links, cases, history_runs + results)
    diagnostics = masked(book, excluded, original)
    if (
        digest(diagnostics) != frozen["audit"]
        or digest(sorted(excluded)) != frozen["excluded"]
    ):
        raise ValueError("changed 304 sample")
    print({k: len(v) for k, v in diagnostics.items()}, flush=True)
    persist(out / "audit310", diagnostics)
    persist(
        out / "lock310",
        dict(
            version=310,
            supplement=digest(supplement_laws),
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
        "statute",
        "forward",
        "reverse",
        "out",
    ):
        p.add_argument(name, type=Path)
    p.add_argument("--backwards", action="store_true")
    run(**vars(p.parse_args()))
