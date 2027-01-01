"""378. Register order-independent predictions before scoring diagnostic exams."""

import argparse
from hashlib import sha256
from pathlib import Path

from . import run_route372 as prior
from .run_route372 import (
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
    ARMS,
)
from law_rag.reasoning.atom378_index import Matcher
from law_rag.reasoning.atom378_syntax import stats as summarize

LOCK = span.DATA / "exam_atom378_lock.json"


def code():
    folder = Path(__file__).resolve().parents[1]
    files = [
        Path(__file__),
        Path(__file__).with_name("score_atom378.py"),
        *(folder / "law_rag/reasoning").glob("atom378_*.py"),
    ]
    return digest(
        [prior.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}]
    )


class Engine(prior.Engine):
    def search(self, q):
        paths, log = super().search(q)
        if log["automatic"] == "disputed":
            return paths, log
        _, request, _, path = self.registry.atoms(q)
        if path and (
            self.arm != "reduced" or request.kind in ("predicate", "remedies")
        ):
            return [*paths, path], dict(log, atomic=True)
        return paths, dict(log, atomic=False)

    def decide(self, q, primary, extra):
        check, log = super().decide(q, primary, extra)
        state, request, _, _ = self.registry.atoms(q)
        if state == "conflict" and (
            self.arm != "reduced" or request.kind in ("predicate", "remedies")
        ):
            return dict(check, state="CONFLICT", review=True), dict(
                log, stop="atomic_conflict"
            )
        return check, log


def previous(root, year):
    lock = core.read(prior.LOCK)
    before = core.checked(
        root / "route372/normal" / f"route{year}", lock["predictions"][str(year)]
    )
    if (
        before["year"] != year
        or before["code"] != prior.code()
        or lock["code"] != prior.code()
    ):
        raise ValueError("changed 372 replay")
    return before


def diagnose(groups, idx, before):
    queries = ((k, q) for _, g in groups for _, k, q in g)
    out = []
    for (key, q), c, row in zip(
        queries, span.flatten(before["records"]["full"]), before["audit"], strict=True
    ):
        if key != c["claim"] or key != row["claim"] or q.key != c["query"]:
            raise ValueError("claim drift")
        out.append(idx.inspect_atoms(q, row))
    return out


def evaluate(folder, pool, root, year, backwards):
    out = root / "atom378" / ("reverse" if backwards else "normal")
    private(out)
    before = previous(root, year)
    ancestor = prior.previous(root, year)
    if before["prior"] != digest(ancestor):
        raise ValueError("unbound 366 run")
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
    print(year, summarize(audit))
    persist(
        out / f"atom{year}",
        dict(
            year=year,
            records=records,
            code=code(),
            prior=digest(before),
            paper=digest(rows),
            audit=audit,
        ),
    )


def freeze(root):
    folder = root / "atom378"
    pins = {}
    for y in DAYS:
        name = f"atom{y}"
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
        folder / "lock378",
        dict(
            version=378,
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
