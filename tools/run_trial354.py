"""354. Run standalone transfer and paired development replays. Never read keys."""

import argparse
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from . import run_span348 as span, run_bridge328 as bridge
from .prepare_trial354 import YEAR, DAY, checked, requests
from .independent_trial354 import replay, overlap
from .index_trial354 import build
from .run_span348 import core, base, private, persist, digest, flatten, SyntaxEngine
from law_rag.reasoning.trial354_audit import audit
from law_rag.reasoning.trial354_index import Matcher, text
from law_rag.reasoning.span348_controls import check

YEARS = (YEAR, *span.YEARS)
LOCK = span.DATA / "exam_trial354_lock.json"


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "tools").glob("*trial354.py"),
        *(root / "law_rag/reasoning").glob("trial354_*.py"),
    ]
    return digest(
        [span.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}]
    )


def controls(idx, q):
    for path, reading in idx.additions(q):
        # Generate both variants for the same participant and preserve the
        # narrower suspect scope when testing the punctuation alternative.
        claim = text(q.text)
        i = (reading.affirmed if reading.sign(claim) else reading.denied).index(claim)
        pair = slice(i // 2 * 2, i // 2 * 2 + 2)
        yield from check(
            idx,
            q,
            path,
            replace(
                reading, affirmed=reading.affirmed[pair], denied=reading.denied[pair]
            ),
        )


def development(root, batch, idx):
    y = batch["year"]
    day = core.validate(batch)
    queries = core.tasks(batch)
    keys = {q.key for q in queries}
    primary, a = span.verified(
        root / "a", root / "b", f"channels{y}", core.code(), day, keys
    )
    routes, b = span.verified(
        root / "a", root / "b", f"routes{y}", span.extra.code(), day, keys
    )
    frozen = core.read(bridge.prior.prior.prior.LOCK)
    if dict(batch=digest(batch), primary=a, routes=b) != frozen["inputs"][str(y)]:
        raise ValueError("changed development channels")
    records = {}
    for name, mask in (("full", ()), ("reduced", span.MASK)):
        records[name] = base.assemble(batch, SyntaxEngine(idx, mask), primary, routes)[
            "records"
        ]
    old = core.checked(root / f"span{y}", core.read(span.LOCK)["predictions"][str(y)])
    if old["index"] != idx.manifest or old["batch"] != digest(batch):
        raise ValueError("changed retrieval baseline")
    diagnostics = []
    for values in zip(
        queries,
        old["rows"],
        flatten(old["records"]["344"]),
        flatten(old["records"]["348_reduced"]),
        flatten(records["reduced"]),
        strict=True,
    ):
        result = audit(idx, *values)
        if result:
            diagnostics.append(result)
    return records, diagnostics


def run(folder, pool, root, out, year, backwards=False):
    private(out)
    if (
        YEARS != (2014, 2019, 2020)
        or year not in YEARS
        or span.code() != core.read(span.LOCK)["code"]
    ):
        raise ValueError("unregistered run")
    if year == YEAR:
        rows, day = checked(core.read(root / "input/paper")), DAY
    else:
        batch, day = core.subjects(pool, year)
        rows = batch["rows"]
    idx, info = build(folder, pool, root, day, Matcher, backwards)
    records = dict(standalone=replay(rows, day, idx))
    diagnostics = []
    if year != YEAR:
        arms, diagnostics = development(root, batch, idx)
        records.update(arms)
    checks = [
        c
        for _, group in requests(rows, day)
        for _, _, q in group
        for c in controls(idx, q)
    ]
    if not all(c["ok"] for c in checks):
        raise ValueError("counterfactual failed")
    persist(
        out / f"trial{year}",
        dict(
            year=year,
            paper=digest(rows),
            info=info,
            records=records,
            controls=checks,
            diagnostics=diagnostics,
        ),
    )


def freeze(pool, root, out, other):
    private(out)
    trials = {}
    for y in YEARS:
        name = f"trial{y}"
        run = core.read(out / name)
        if (
            run["year"] != y
            or run != core.read(other / name)
            or (out / name).samefile(other / name)
        ):
            raise ValueError("missing or inconsistent reverse replay")
        trials[str(y)] = digest(run)
    batches = [core.subjects(pool, y) for y in span.YEARS]
    shared = overlap(
        checked(core.read(root / "input/paper")),
        DAY,
        [(b["rows"], day) for b, day in batches],
    )
    persist(
        out / "lock354",
        dict(
            version=354,
            prior=digest(core.read(span.LOCK)),
            code=code(),
            transfer=YEAR,
            development=list(span.YEARS),
            overlap=shared,
            predictions=trials,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool", "root", "out"):
        p.add_argument(name, type=Path)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--year", type=int, choices=YEARS)
    mode.add_argument("--freeze", type=Path)
    p.add_argument("--backwards", action="store_true")
    args = p.parse_args()
    if args.freeze:
        freeze(args.pool, args.root, args.out, args.freeze)
    else:
        run(args.folder, args.pool, args.root, args.out, args.year, args.backwards)
