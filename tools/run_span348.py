"""348. Freeze cross-source diagnostics and decisions before reading development labels."""

import argparse
from hashlib import sha256
from pathlib import Path
from . import run_join344 as prior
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
from . import prepare_span348 as archive
from law_rag.reasoning.span348_controls import check
from law_rag.reasoning.span348_index import Index as Matcher
from law_rag.reasoning.span348_audit import diagnose

LOCK = DATA / "exam_span348_lock.json"
NAMES = ("344", "344_reduced", "348", "348_reduced")


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("span348_*.py"),
        *(root / "tools").glob("*span348.py"),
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
        records["348" + suffix] = result["records"]
    # Inspect baseline diagnostics only after both inference passes.
    y = batch["year"]
    old = core.checked(
        previous / f"join{y}", core.read(prior.LOCK)["predictions"][str(y)]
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
        if source["query"] != q.key:
            raise ValueError("claim reordered")
        rank = idx.find(q)
        wide, mixed = idx.candidates[q]
        linked = idx.baseline[q]
        diagnostic = diagnose(idx, q, source, full, wide, linked, mixed)
        proofs = list(idx.evidence(q))
        paths = [p for p, r in proofs]
        cohort = source["cohort"] if not source["licences"] else None
        rows.append(
            dict(
                query=q.key,
                claim=source["claim"],
                baseline=digest(source),
                audit=diagnostic,
                cohort=cohort,
                rank=digest(rank),
                wide=digest(wide),
                linked=digest(linked),
                licences=[p["method"] for p in paths],
                proofs=[digest(p) for p in paths],
                mixed=digest(mixed),
                controls=[c for p, r in proofs for c in check(idx, q, p, r)],
            )
        )
    return dict(
        year=y,
        batch=digest(batch),
        index=idx.manifest,
        catalog=len(idx.search.catalog),
        additional=len(idx.supplement.docs),
        archive=idx.supplement.manifest,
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
    supplement_dir,
    out,
    backwards=False,
):
    private(out)
    old = core.read(prior.LOCK)
    bridge = prior.prior.prior.prior
    predecessor = bridge.prior
    checkpoint = core.read(bridge.LOCK)
    scope_lock = core.read(prior.prior.LOCK)
    scope_base = core.read(prior.prior.prior.LOCK)
    baseline = core.read(predecessor.LOCK)
    intermediate = core.read(predecessor.prior.LOCK)
    frozen = core.read(predecessor.prior.prior.LOCK)
    if (
        YEARS != (2019, 2020)
        or old["code"] != prior.code()
        or old["prior"] != digest(scope_lock)
        or scope_lock["prior"] != digest(scope_base)
        or scope_base["prior"] != digest(checkpoint)
        or checkpoint["prior"] != digest(baseline)
        or core.read(previous / "lock344") != old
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
    applications = archive.load(supplement_dir)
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
        laws_at_date = bridge.expand(law_book, versions, day)
        restored, _ = bridge.restore(index, linked, laws_at_date)
        idx = Matcher(
            linked,
            restored,
            laws_at_date,
            index.graph,
            reverse=backwards,
            applications=applications,
        )
        result = evaluate(batch, idx, primary, routes, previous)
        result["manifest"] = linked.manifest
        del idx
        persist(out / f"span{y}", result)
        predictions[str(y)] = digest(result)
        print(y, result["catalog"], result["passages"], flush=True)
    persist(
        out / "lock348",
        dict(
            version=348,
            applications=archive.PIN,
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
        "supplement_dir",
        "out",
    ):
        p.add_argument(name, type=Path)
    p.add_argument("--backwards", action="store_true")
    run(**vars(p.parse_args()))
