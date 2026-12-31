"""334. Freeze retrieval coverage diagnostics and decisions before reading development labels."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from . import run_bridge328 as prior
from .run_bridge328 import (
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
from . import prepare_bridge328 as snapshots
from law_rag.reasoning.syntax322_index import SyntaxEngine
from law_rag.reasoning.link334_index import Index as Matcher, controls
from law_rag.reasoning.link334_audit import diagnose

LOCK = DATA / "exam_link334_lock.json"
NAMES = ("328", "328_reduced", "334", "334_reduced")


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("link334_*.py"),
        *(root / "tools").glob("*link334.py"),
    ]
    return digest(
        [
            prior.code(),
            snapshots.PIN,
            {p.name: sha256(p.read_bytes()).hexdigest() for p in files},
        ]
    )


def evaluate(batch, linked, restored, laws, graph, primary, routes, backwards):
    # Only query objects and source material are visible to the new channel.
    idx = Matcher(linked, restored, laws, graph, backwards)
    records = {}
    for suffix, mask in (("", ()), ("_reduced", MASK)):
        result = base.assemble(batch, SyntaxEngine(idx, mask), primary, routes)
        records["334" + suffix] = result["records"]
    previous = prior.evaluate(batch, linked, restored, laws, primary, routes, backwards)
    records.update({k: previous["records"][k] for k in NAMES[:2]})
    rows = []
    for q, old, full, reduced, new, limited in zip(
        core.tasks(batch),
        previous["rows"],
        *(flatten(records[k]) for k in NAMES),
        strict=True,
    ):
        if q.key != old["query"] or any(
            c["claim"] != old["claim"] for c in (full, reduced, new, limited)
        ):
            raise ValueError("misaligned cohort")
        hits = idx.find(q)
        paths = idx.match(q)
        rows.append(
            dict(
                query=q.key,
                claim=old["claim"],
                baseline=digest(old),
                audit=diagnose(old, full, idx.search.catalog, hits),
                rank=digest(hits),
                licences=[p["method"] for p in paths],
                proofs=[digest(p) for p in paths],
                controls=controls(idx, q, paths),
            )
        )
    return dict(
        year=batch["year"],
        batch=digest(batch),
        manifest=linked.manifest,
        index=idx.manifest,
        previous=previous["index"],
        catalog=len(idx.search.catalog),
        passages=len(idx.search.keys),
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
    predecessor = prior.prior
    baseline = core.read(predecessor.LOCK)
    intermediate = core.read(predecessor.prior.LOCK)
    frozen = core.read(predecessor.prior.prior.LOCK)
    if (
        YEARS != (2019, 2020)
        or old["code"] != prior.code()
        or old["prior"] != digest(baseline)
        or baseline["prior"] != digest(intermediate)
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
    if digest(records) != old["editions"]:
        raise ValueError("changed editions")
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
        laws_at_date = prior.expand(law_book, versions, day)
        restored, _ = prior.restore(index, linked, laws_at_date)
        result = evaluate(
            batch,
            linked,
            restored,
            laws_at_date,
            index.graph,
            primary,
            routes,
            backwards,
        )
        persist(out / f"link{y}", result)
        predictions[str(y)] = digest(result)
        print(y, result["catalog"], result["passages"], flush=True)
    persist(
        out / "lock334",
        dict(
            version=334,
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
