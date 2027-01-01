"""486. Register order-independent predictions before scoring diagnostic exams."""

import argparse
from hashlib import sha256
from pathlib import Path

from . import run_reach480 as prior
from types import SimpleNamespace
from .run_reach480 import (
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
from law_rag.reasoning.issue486_index import Matcher, probes as issue_checks
from law_rag.reasoning.reach480_index import probes as reach_checks
from law_rag.reasoning.bind474_index import probes as bind_checks
from law_rag.reasoning.split468_index import probes as split_checks
from law_rag.reasoning.proof462_index import probes as proof_checks
from law_rag.reasoning.guard456_index import probes as ordered_checks
from law_rag.reasoning.clause420_index import probes as guard_checks
from law_rag.reasoning.role414_index import probes as voice_checks
from law_rag.reasoning.dep384_index import Isolated, check_permutations
from law_rag.reasoning.issue486_index import summarize

ARMS = (*prior.ARMS, "combined486", "generic486")
LOCK = span.DATA / "exam_issue486_lock.json"


def code():
    folder = Path(__file__).resolve().parents[1]
    files = [
        Path(__file__),
        Path(__file__).with_name("score_issue486.py"),
        *(folder / "law_rag/reasoning").glob("issue486_*.py"),
    ]
    return digest(
        [prior.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}]
    )


Engine = prior.Engine


def previous(root, year):
    lock = core.read(prior.LOCK)
    before = core.checked(
        root / "reach480/normal" / f"reach{year}", lock["predictions"][str(year)]
    )
    if (
        before["year"] != year
        or before["code"] != prior.code()
        or lock["code"] != prior.code()
    ):
        raise ValueError("changed 480 replay")
    return before


def diagnose(groups, idx, before, records):
    queries = ((n, q, k) for n, (_, g) in enumerate(groups) for _, k, q in g)
    out = []
    for (n, q, key), prior_claim, row, final in zip(
        queries,
        span.flatten(before["records"]["full"]),
        before["audit"],
        span.flatten(records["full"]),
        strict=True,
    ):
        if key != prior_claim["claim"]:
            raise ValueError("claim drift")
        out.append(idx.report(q, prior_claim, row, final, n))
    return out


def evaluate(folder, pool, root, year, backwards):
    revision = code()
    out = root / "issue486" / ("reverse" if backwards else "normal")
    private(out)
    before = previous(root, year)
    ancestor = before
    stage = prior
    for version in (
        474,
        468,
        462,
        456,
        450,
        444,
        438,
        432,
        426,
        420,
        414,
        408,
        402,
        396,
        390,
        384,
        378,
        372,
        366,
    ):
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
        if name in (
            "voice438",
            "effects",
            "assessment",
            "generic444",
            "combined450",
            "generic450",
            "combined456",
            "generic456",
            "combined462",
            "generic462",
            "combined468",
            "generic468",
            "combined474",
            "generic474",
            "combined480",
            "generic480",
            "combined486",
            "generic486",
        ):
            app = Isolated(SimpleNamespace(semantic=getattr(idx, name)))
        elif name == "tracks":
            app = Isolated(SimpleNamespace(semantic=idx.tracks))
        elif name == "scenes":
            app = Isolated(SimpleNamespace(semantic=idx.scenes))
        elif name in (
            "isolated",
            "general",
            "portable",
            "roles",
            "clauses",
            "scoped_clauses",
        ):
            reader = {
                "portable": idx.fresh,
                "isolated": idx.alignment,
                "general": idx.general,
                "roles": idx.roles,
                "clauses": idx.clauses,
                "scoped_clauses": idx.scoped_clauses,
            }[name]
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
    audit = diagnose(groups, idx, before, records)
    probes = dict(
        legacy=check_permutations(idx),
        roles=voice_checks(idx),
        guards=guard_checks(idx),
        ordered=ordered_checks(idx),
        proof=proof_checks(idx),
        split=split_checks(idx),
        bind=bind_checks(idx),
        reach=reach_checks(idx),
        issue=issue_checks(idx),
    )
    if revision != code():
        raise ValueError("source changed during inference")
    print(year, summarize(audit), probes)
    persist(
        out / f"issue{year}",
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
    folder = root / "issue486"
    pins = {}
    for y in DAYS:
        name = f"issue{y}"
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
        folder / "lock486",
        dict(
            version=486,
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
