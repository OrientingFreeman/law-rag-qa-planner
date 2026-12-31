"""328. Freeze source and language diagnostics and decisions before reading development labels."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from . import run_syntax322 as prior
from .run_syntax322 import (
    YEARS,
    MASK,
    DATA,
    core,
    extra,
    verified,
    private,
    persist,
    digest,
    base,
    Index,
    Linked,
    Aligned,
    flatten,
    library,
    editions,
    load,
)
from law_rag.reasoning.syntax322_audit import DECIDED
from law_rag.reasoning.syntax322_scope import ANAPHOR, COMPOUND
from law_rag.reasoning.syntax322_standard import analyze
from law_rag.reasoning.syntax322_index import StandardIndex, SyntaxEngine, Query
from law_rag.reasoning.bridge328_index import Bridge
from law_rag.reasoning.bridge328_history import expand
from law_rag.reasoning.bridge328_holdings import restore
from . import prepare_bridge328 as snapshots

LOCK = DATA / "exam_bridge328_lock.json"
NAMES = ("322", "322_reduced", "328", "328_reduced")


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("bridge328_*.py"),
        *(root / "tools").glob("*bridge328.py"),
    ]
    return digest(
        [
            prior.code(),
            snapshots.PIN,
            {p.name: sha256(p.read_bytes()).hexdigest() for p in files},
        ]
    )


def controls(idx):
    checked = []
    for group in idx.extra.values():
        for e, member in group:
            text = e.reading.raw
            for variant, trial, expected in (
                ("original", text, True),
                ("exception", "다만, " + text, False),
            ):
                paths, _ = idx.bridge(Query(trial, idx.book.day))
                hits = [p["truth"] for p in paths if p["binding"] == e.stamp]
                if hits != ([True] if expected else []):
                    raise ValueError("unbound control")
                checked.append((e.stamp, variant, bool(member)))
    return dict(counts=Counter(k for _, k, _ in checked), hash=digest(sorted(checked)))


def reason(q):
    x = analyze(q)[0].syntax
    stem = x.surface.stem
    for label, flag in (
        ("context", q.context),
        ("anaphor", ANAPHOR.search(stem)),
        ("compound", COMPOUND.search(stem)),
        ("quote", any(c in stem for c in "「“‘(")),
        ("multi", len(x.segments) > 2),
    ):
        if flag:
            return label
    return next((k for k, *_ in x.marks if k not in ("time", "if", "limit")), "mode")


def evaluate(batch, linked, restored, laws, primary, routes, backwards):
    old = StandardIndex(linked, backwards)
    idx = Bridge(linked, restored, laws, backwards)
    records = {}
    for suffix, mask in (("", ()), ("_reduced", MASK)):
        for name, app in (("322", old), ("328", idx)):
            result = base.assemble(batch, SyntaxEngine(app, mask), primary, routes)
            records[name + suffix] = result["records"]
    rows = []
    for q, full, reduced, new, limited in zip(
        core.tasks(batch), *(flatten(records[k]) for k in NAMES), strict=True
    ):
        if any(item["claim"] != full["claim"] for item in (reduced, new, limited)):
            raise ValueError("misaligned cohort")
        _, state = old.compare(q)
        paths, reach = idx.bridge(q)
        unresolved = reduced["state"] not in DECIDED
        rows.append(
            dict(
                query=q.key,
                claim=full["claim"],
                unresolved=unresolved,
                baseline=state,
                detail=reason(q) if unresolved and state == "review" else None,
                reach=reach,
                proofs=[digest(p) for p in paths],
                member=any(p["member"] for p in paths),
            )
        )
    return dict(
        year=batch["year"],
        batch=digest(batch),
        manifest=linked.manifest,
        index=idx.manifest,
        sources=idx.stats,
        controls=controls(idx),
        records=records,
        rows=rows,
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
    directory,
    out,
    backwards=False,
):
    private(out)
    old = core.read(prior.LOCK)
    intermediate = core.read(prior.prior.LOCK)
    frozen = core.read(prior.prior.prior.LOCK)
    if (
        YEARS != (2019, 2020)
        or old["code"] != prior.code()
        or old["prior"] != digest(intermediate)
        or intermediate["prior"] != digest(frozen)
    ):
        raise ValueError("requires frozen development inputs")
    docs, laws, history, _, warnings, _ = core.src.materials(
        folder, pool, court, supplement, source
    )
    supplement_laws = load(statute)
    if digest(supplement_laws) != frozen["supplement"]:
        raise ValueError("changed law library")
    versions, records = snapshots.load(directory)
    predictions = {}
    for y in YEARS:
        batch, day = core.subjects(pool, y)
        keys = {q.key for q in core.tasks(batch)}
        book = core.Book(core.Timeline(docs, day, [], warnings), history)
        index = Index(book, reverse=backwards)
        law_book = library(editions(history, laws, supplement_laws), day)
        linked = Linked(index, Aligned(index, reverse=backwards), law_book)
        primary, a = verified(forward, reverse, f"channels{y}", core.code(), day, keys)
        routes, b = verified(forward, reverse, f"routes{y}", extra.code(), day, keys)
        if dict(batch=digest(batch), primary=a, routes=b) != frozen["inputs"][str(y)]:
            raise ValueError("changed input")
        laws_at_date = expand(law_book, versions, day)
        restored, counts = restore(index, linked, laws_at_date)
        result = evaluate(
            batch, linked, restored, laws_at_date, primary, routes, backwards
        )
        result["candidates"] = counts
        result["holdings"] = dict(
            before=linked.status,
            after=restored.status,
            supplement=sum(map(len, restored.index.values()))
            - restored.status["accepted"],
        )
        persist(out / f"bridge{y}", result)
        predictions[str(y)] = digest(result)
        print(y, result["sources"], result["controls"], flush=True)
    persist(
        out / "lock328",
        dict(
            version=328,
            editions=digest(records),
            role="development",
            code=code(),
            prior=digest(old),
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
        "statute",
        "forward",
        "reverse",
        "directory",
        "out",
    ):
        p.add_argument(name, type=Path)
    p.add_argument("--backwards", action="store_true")
    run(**vars(p.parse_args()))
