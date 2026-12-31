"""322. Freeze language diagnostics and decisions before reading development labels."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from . import run_propose316 as prior
from .run_propose316 import (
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
    Automatic,
    library,
    editions,
    load,
)
from law_rag.reasoning.syntax322_audit import audit
from law_rag.reasoning.syntax322_korean import PREDICATES
from law_rag.reasoning.syntax322_standard import analyze
from law_rag.reasoning.syntax322_index import StandardIndex, SyntaxEngine, Query

LOCK = DATA / "exam_syntax322_lock.json"
NAMES = ("316", "316_reduced", "322", "322_reduced")


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("syntax322_*.py"),
        *(root / "tools").glob("*syntax322.py"),
    ]
    return digest(
        [prior.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}]
    )


def controls(idx):
    """Round trip the actual licensed sentences; do not count them as new questions."""
    rows = []
    for key, entries in idx.index.items():
        for entry in entries:
            x = entry.reading.syntax.surface
            cases = [("original", entry.raw, True)]
            if key[0] == "predicate" and x.mode in (
                "permission",
                "duty",
                "need",
                "possibility",
            ):
                same, opposite = PREDICATES[x.mode][:: 1 if x.sign else -1]
                cases.append(("flip", x.stem + opposite[0], False))
                if x.mode == "duty" and x.sign:
                    alt = "할의무가있다" if x.ending != "할의무가있다" else "해야한다"
                    cases.append(("reword", x.stem + alt, True))
            cases.append(("qualified", "다만, " + entry.raw, None))
            if len(entry.reading.syntax.segments) > 1:
                pos = entry.reading.syntax.segments[-1][1]
                cases.append(("drop_prefix", x.text[pos:], None))
            for kind, text, expected in cases:
                ps, _ = idx.compare(Query(text, idx.book.day))
                observed = [p["truth"] for p in ps if p["binding"] == entry.stamp]
                if observed != ([] if expected is None else [expected]):
                    raise ValueError("changed source control " + kind)
                rows.append((entry.stamp, kind, digest(text), expected))
    return dict(counts=Counter(k for _, k, _, _ in rows), hash=digest(sorted(rows)))


def flatten(rows):
    return (c for r in rows for c in r["checks"])


def evaluate(batch, linked, primary, routes, backwards):
    idx = StandardIndex(linked, backwards)
    records = {}
    for suffix, mask in (("", ()), ("_reduced", MASK)):
        for name, app in (
            ("316", Automatic(linked, mask)),
            ("322", SyntaxEngine(idx, mask)),
        ):
            result = base.assemble(batch, app, primary, routes)
            records[name + suffix] = result["records"]
    rows = []
    for q, full, reduced, new, limited in zip(
        core.tasks(batch), *(flatten(records[k]) for k in NAMES), strict=True
    ):
        row = audit(q, full, reduced)
        if any(item["claim"] != full["claim"] for item in (new, limited)):
            raise ValueError("misaligned claims")
        v, state = analyze(q)
        paths, reason = idx.compare(q)
        rows.append(
            dict(
                row,
                state=state,
                trace=v.trace() if v else None,
                reach=reason,
                proofs=[digest(p) for p in paths],
                claim=full["claim"],
            )
        )
    return dict(
        year=batch["year"],
        batch=digest(batch),
        manifest=linked.manifest,
        index=idx.manifest,
        sources=idx.counts,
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
    out,
    backwards=False,
):
    private(out)
    old = core.read(prior.LOCK)
    frozen = core.read(prior.prior.LOCK)
    if (
        YEARS != (2019, 2020)
        or old["code"] != prior.code()
        or old["prior"] != digest(frozen)
    ):
        raise ValueError("requires frozen development inputs")
    docs, laws, history, _, warnings, _ = core.src.materials(
        folder, pool, court, supplement, source
    )
    supplement_laws = load(statute)
    if digest(supplement_laws) != frozen["supplement"]:
        raise ValueError("changed law library")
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
        result = evaluate(batch, linked, primary, routes, backwards)
        persist(out / f"syntax{y}", result)
        predictions[str(y)] = digest(result)
        print(y, result["sources"], result["controls"], flush=True)
    persist(
        out / "lock322",
        dict(
            version=322,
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
        "out",
    ):
        p.add_argument(name, type=Path)
    p.add_argument("--backwards", action="store_true")
    run(**vars(p.parse_args()))
