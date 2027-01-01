"""359. Replay every query through cutoff-specific primary and alternative channels."""

import argparse
from pathlib import Path
from hashlib import sha256

from .prepare_port360 import core, span, DAYS, PINS, channels, digest, private, persist
from .prepare_trial354 import YEAR, checked, common, remove_heading, base
from . import run_trial354 as previous
from law_rag.reasoning.port360_matrix import parse


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        Path(__file__),
        root / "tools/prepare_port360.py",
        *(root / "law_rag/reasoning").glob("port360_*.py"),
    ]
    return digest(
        [previous.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}]
    )


def paper(pool, root, year):
    if year == YEAR:
        return checked(core.read(root / "input/paper"))
    batch, day = core.subjects(pool, year)
    if day != DAYS[year]:
        raise ValueError("unexpected date")
    return batch["rows"]


def tasks(rows, day):
    seen = set()
    for row in rows:
        task = parse(row)
        layout = task.layout
        if not layout.labels or len(set(layout.labels)) != len(layout.labels):
            raise ValueError("missing labels")
        group = []
        for i, (label, raw) in enumerate(
            zip(layout.labels, layout.claims, strict=True)
        ):
            context = task.contexts[i] if task.contexts else common(row[0])
            claim = task.statement(remove_heading(raw, layout))
            q = base.isolated(
                row[0], layout, dict(day=day, claim=claim, context=context)
            )
            key = digest([row[0], label, raw])
            if key in seen or not q.text.strip():
                raise ValueError("repeated or blank assertion")
            seen.add(key)
            group.append((label, key, q))
        yield task, group


def collect(pool, root, year, primary, routes, info):
    out = root / "port"
    private(out)
    day = DAYS[year]
    if primary.day != day or routes.day != day or info["day"] != day:
        raise ValueError("different cutoffs")
    rows = paper(pool, root, year)
    queries = [q for t, g in tasks(rows, day) for _, _, q in g]
    results = {}
    for order in (queries, reversed(queries)):
        for q in order:
            packet = primary.search(q)
            paths, detail = routes.search(q)
            both = dict(primary=packet, extra=dict(paths=paths, detail=detail))
            if results.setdefault(q.key, both) != both:
                raise ValueError("order-dependent channel")
    persist(
        out / f"channels{year}",
        dict(
            code=code(),
            day=day,
            info=info,
            paper=digest(rows),
            certificates=PINS[year],
            answers=results,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("folder", "pool", "rules", "links", "root"):
        p.add_argument(n, type=Path)
    p.add_argument("year", type=int, choices=DAYS)
    a = p.parse_args()
    readers = channels(**vars(a), pin=PINS[a.year])
    collect(a.pool, a.root, a.year, *readers)
