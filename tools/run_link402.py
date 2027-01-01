"""402. Register order-independent predictions before scoring diagnostic exams."""

import argparse
from hashlib import sha256
from pathlib import Path

from . import run_ratio396 as prior
from types import SimpleNamespace
from .run_ratio396 import (
    old,
    core,
    span,
    digest,
    persist,
    private,
    build,
    paper,
    projection_groups,
    stamp,
    DAYS,
)
from law_rag.reasoning.link402_index import Matcher
from law_rag.reasoning.dep384_index import Isolated, check_permutations
from law_rag.reasoning.link402_audit import summarize

ARMS = prior.ARMS
LOCK = span.DATA / "exam_link402_lock.json"


def code():
    folder = Path(__file__).resolve().parents[1]
    files = [
        Path(__file__),
        Path(__file__).with_name("score_link402.py"),
        *(folder / "law_rag/reasoning").glob("link402_*.py"),
    ]
    return digest(
        [prior.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}]
    )


Engine = prior.Engine


def previous(root, year):
    lock = core.read(prior.LOCK)
    before = core.checked(
        root / "ratio396/normal" / f"ratio{year}", lock["predictions"][str(year)]
    )
    if (
        before["year"] != year
        or before["code"] != prior.code()
        or lock["code"] != prior.code()
    ):
        raise ValueError("changed 396 replay")
    return before


def diagnose(groups, idx, before):
    queries = ((k, q) for _, g in groups for _, k, q in g)
    out = []
    for (key, q), c, row in zip(
        queries, span.flatten(before["records"]["full"]), before["audit"], strict=True
    ):
        if key != c["claim"] or key != row["claim"] or q.key != c["query"]:
            raise ValueError("claim drift")
        out.append(idx.report(q, row))
    return out


def evaluate(folder, pool, root, year, backwards):
    revision = code()
    out = root / "link402" / ("reverse" if backwards else "normal")
    private(out)
    before = previous(root, year)
    ancestor = before
    stage = prior
    for version in (390, 384, 378, 372, 366):
        previous_run = stage.previous(root, year)
        if ancestor["prior"] != digest(previous_run):
            raise ValueError(f"unbound {version} run")
        ancestor = previous_run
        stage = stage.prior
    base = core.checked(root / "port/normal" / f"port{year}", ancestor["prior"])
    packet = core.checked(root / "port" / f"channels{year}", base["channels"])
    rows = paper(pool, root, year)
    groups = list(projection_groups(rows, DAYS[year]))
    idx, info = build(folder, pool, root, DAYS[year], Matcher, backwards)
    if (
        ancestor["prior"] != core.read(old.LOCK)["predictions"][str(year)]
        or not (digest(rows) == before["paper"] == base["paper"])
        or stamp(idx.book, idx.book.current) != packet["info"]
        or info != base["info"]
    ):
        raise ValueError("changed baseline")
    records = {}
    for name in (reversed(ARMS) if backwards else ARMS):
        if name in ("isolated", "general"):
            reader = idx.general if name == "general" else idx.alignment
            app = Isolated(SimpleNamespace(semantic=reader))
        else:
            app = Engine(idx, name)
        records[name] = old.evaluate(
            groups, app, None if name == "standalone" else packet["answers"]
        )
        for rec in records[name]:
            if rec["answer"] is not None and any(
                c["state"] not in ("TRUE", "FALSE") for c in rec["checks"]
            ):
                raise ValueError("partial projection")
    audit = diagnose(groups, idx, before)
    probes = check_permutations(idx)
    if revision != code():
        raise ValueError("source changed during inference")
    print(year, summarize(audit), probes)
    persist(
        out / f"link{year}",
        dict(
            year=year,
            records=records,
            code=revision,
            prior=digest(before),
            paper=digest(rows),
            audit=audit,
            probes=probes,
        ),
    )


def freeze(root):
    folder = root / "link402"
    pins = {}
    for y in DAYS:
        name = f"link{y}"
        a, b = folder / "normal" / name, folder / "reverse" / name
        row = core.read(a)
        if (
            a.samefile(b)
            or a.read_bytes() != b.read_bytes()
            or row["code"] != code()
            or row["year"] != y
            or row["prior"] != digest(previous(root, y))
            or set(row["records"]) != set(ARMS)
        ):
            raise ValueError("invalid replay")
        pins[str(y)] = digest(row)
    persist(
        folder / "lock402",
        dict(
            version=402,
            code=code(),
            role="diagnostic",
            prior=digest(core.read(prior.LOCK)),
            predictions=pins,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("folder", "pool", "root"):
        p.add_argument(n, type=Path)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--year", type=int, choices=DAYS)
    mode.add_argument("--freeze", action="store_true")
    p.add_argument("--backwards", action="store_true")
    args = p.parse_args()
    if args.freeze:
        freeze(args.root)
    else:
        evaluate(args.folder, args.pool, args.root, args.year, args.backwards)
