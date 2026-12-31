"""316. Prepare source-only prompts or freeze private proposal and exam traces."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path

from . import run_cite310 as prior
from .run_cite310 import (
    core,
    extra,
    verified,
    private,
    persist,
    digest,
    base,
    MASK,
    YEARS,
    DATA,
    Index,
    Linked,
    Aligned,
    Automatic,
    library,
    editions,
    load,
)
from law_rag.reasoning.propose316_engine import METHODS, readings, build
from law_rag.reasoning.propose316_local import ARMS
from law_rag.reasoning.propose316_plan import select, packet, titles
from law_rag.reasoning.align304_apply import claim

LOCK = DATA / "exam_propose316_lock.json"
NAMES = tuple(n + s for n in ("310", *METHODS) for s in ("", "_reduced"))


def code():
    root = Path(__file__).resolve().parents[1]
    lib = root / "law_rag/reasoning"
    files = [
        *lib.glob("propose316_*.py"),
        *(root / "tools").glob("*propose316.py"),
        *(
            lib / name
            for name in (
                "exam_live.py",
                "exam_variants.py",
                "inference_concepts.py",
                "rules280_concepts.py",
            )
        ),
    ]
    return digest(
        [prior.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}]
    )


def reach(queries, checks, eligible, sampled):
    """Post-inference coverage only. No truth value or projected answer is assigned."""
    counts = Counter()
    for q, c in zip(queries, checks, strict=True):
        if c["state"] in ("TRUE", "FALSE"):
            continue
        if q.context or q.goal or q.topic or q.hold:
            reason = "scope"
        elif not (p := claim(q.text)):
            reason = "parse"
        elif p.key in sampled:
            reason = "in_sample"
        elif p.key in eligible:
            reason = "outside_sample"
        else:
            reason = "no_match"
        counts[reason] += 1
    return counts


def coverage(batch, index, records, diagnostics):
    names = titles(index.book)
    selected = diagnostics["decisions"]
    eligible, sampled = set(), set()
    for row, _ in index.reviews:
        if row.old != "references" or row.link.state != "no_anchor":
            continue
        value = packet(row, index.book, names)
        if value and value[0] in diagnostics["sweep"]:
            eligible.add(row.p.key)
            if value[0] in selected:
                sampled.add(row.p.key)
    return {
        name: reach(
            core.tasks(batch),
            (c for rec in records[name] for c in rec["checks"]),
            eligible,
            sampled,
        )
        for name in ("310", "310_reduced")
    }


def evaluate(batch, index, source, law_book, primary, routes, plan, models):
    views, diagnostics = build(index, source.graph, law_book, plan, models)
    records = {}
    for method, target in {"310": index, **views}.items():
        for suffix, mask in (("", ()), ("_reduced", MASK)):
            result = base.assemble(batch, Automatic(target, mask), primary, routes)
            records[method + suffix] = result["records"]
    diagnostics["unresolved"] = coverage(batch, index, records, diagnostics)
    return dict(
        year=batch["year"],
        batch=digest(batch),
        manifest=index.manifest,
        records=records,
        diagnostics=diagnostics,
    )


def run(
    folder,
    pool,
    court,
    supplement,
    source,
    statute,
    forward,
    reverse,
    models,
    out,
    prepare=False,
    backwards=False,
):
    private(models)
    private(out)
    frozen = core.read(prior.LOCK)
    if YEARS != (2019, 2020) or prior.code() != frozen["code"]:
        raise ValueError("development only, pinned 310 implementation required")
    docs, laws, history, _, warnings, _ = core.src.materials(
        folder, pool, court, supplement, source
    )
    supplement_laws = load(statute)
    if digest(supplement_laws) != frozen["supplement"]:
        raise ValueError("different statutes")
    predictions = {}
    for y in YEARS:
        batch, day = core.subjects(pool, y)
        keys = {q.key for q in core.tasks(batch)}
        book = core.Book(core.Timeline(docs, day, [], warnings), history)
        index = Index(book, reverse=backwards)
        law_book = library(editions(history, laws, supplement_laws), day)
        current = Linked(index, Aligned(index, reverse=backwards), law_book)
        if y == YEARS[0]:
            plan = select(current)
            if prepare:
                persist(models / "plan316", plan)
                return
            core.checked(models / "plan316", digest(plan))
            traces = {arm: core.read(models / arm) for arm in ARMS}
            labels = readings(plan, traces)
        primary, a = verified(forward, reverse, f"channels{y}", core.code(), day, keys)
        routes, b = verified(forward, reverse, f"routes{y}", extra.code(), day, keys)
        if dict(batch=digest(batch), primary=a, routes=b) != frozen["inputs"][str(y)]:
            raise ValueError("different development inputs")
        result = evaluate(
            batch, current, index, law_book, primary, routes, plan, labels
        )
        if y == YEARS[0] and result["diagnostics"]["missed"]:
            raise ValueError("incomplete plan replay")
        predictions[str(y)] = digest(result)
        persist(out / f"propose{y}", result)
        print(y, result["diagnostics"]["eligible"], flush=True)
    persist(
        out / "lock316",
        dict(
            version=316,
            role="development",
            prior=digest(frozen),
            code=code(),
            predictions=predictions,
            plan=digest(plan),
            traces={k: digest(v) for k, v in traces.items()},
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
        "statute",
        "forward",
        "reverse",
        "models",
        "out",
    ):
        p.add_argument(name, type=Path)
    p.add_argument("--backwards", action="store_true")
    p.add_argument("--prepare", action="store_true")
    run(**vars(p.parse_args()))
