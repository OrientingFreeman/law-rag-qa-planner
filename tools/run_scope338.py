"""338. Freeze passage diagnostics and decisions before reading development labels."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from . import run_link334 as prior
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
from law_rag.reasoning.link334_index import controls
from law_rag.reasoning.scope338_index import Index as Matcher
from law_rag.reasoning.scope338_audit import review

LOCK = DATA / "exam_scope338_lock.json"
NAMES = ("334", "334_reduced", "338", "338_reduced")


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("scope338_*.py"),
        *(root / "tools").glob("*scope338.py"),
    ]
    return digest(
        [
            prior.code(),
            snapshots.PIN,
            {p.name: sha256(p.read_bytes()).hexdigest() for p in files},
        ]
    )


def evaluate(batch, idx, primary, routes, previous):
    records = {}
    for suffix, mask in (("", ()), ("_reduced", MASK)):
        result = base.assemble(batch, SyntaxEngine(idx, mask), primary, routes)
        records["338" + suffix] = result["records"]
    # Inspect baseline diagnostics only after both inference passes.
    y = batch["year"]
    old = core.checked(
        previous / f"link{y}", core.read(prior.LOCK)["predictions"][str(y)]
    )
    if old["batch"] != digest(batch) or old["index"] != idx.manifest:
        raise ValueError("changed inputs")
    records.update({k: old["records"][k] for k in NAMES[:2]})
    rows = []
    for q, source, full, reduced, new, limited in zip(
        core.tasks(batch),
        old["rows"],
        *(flatten(records[k]) for k in NAMES),
        strict=True,
    ):
        if any(c["claim"] != source["claim"] for c in (full, reduced, new, limited)):
            raise ValueError("misaligned cohort")
        rank, other = idx.experiment.compare(q)
        if rank != idx.find(q):
            raise ValueError("changed ranking")
        diagnostic = review(idx, q, source, full, rank, other)
        paths = idx.additional(q)
        rows.append(
            dict(
                query=q.key,
                claim=source["claim"],
                baseline=digest(source),
                audit=diagnostic,
                rank=digest(rank),
                experiment=digest(other),
                licences=[p["method"] for p in paths],
                proofs=[digest(p) for p in paths],
                controls=controls(idx, q, paths),
            )
        )
    return dict(
        year=y,
        batch=digest(batch),
        index=idx.manifest,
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
    previous,
    out,
    backwards=False,
):
    private(out)
    old = core.read(prior.LOCK)
    predecessor = prior.prior.prior
    checkpoint = core.read(prior.prior.LOCK)
    baseline = core.read(predecessor.LOCK)
    intermediate = core.read(predecessor.prior.LOCK)
    frozen = core.read(predecessor.prior.prior.LOCK)
    if (
        YEARS != (2019, 2020)
        or old["code"] != prior.code()
        or old["prior"] != digest(checkpoint)
        or checkpoint["prior"] != digest(baseline)
        or core.read(previous / "lock334") != old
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
        laws_at_date = prior.prior.expand(law_book, versions, day)
        restored, _ = prior.prior.restore(index, linked, laws_at_date)
        idx = Matcher(linked, restored, laws_at_date, index.graph, backwards)
        result = evaluate(batch, idx, primary, routes, previous)
        result["manifest"] = linked.manifest
        del idx
        persist(out / f"scope{y}", result)
        predictions[str(y)] = digest(result)
        print(y, result["catalog"], result["passages"], flush=True)
    persist(
        out / "lock338",
        dict(
            version=338,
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
        "previous",
        "out",
    ):
        p.add_argument(name, type=Path)
    p.add_argument("--backwards", action="store_true")
    run(**vars(p.parse_args()))
