"""390. Register order-independent predictions before scoring diagnostic exams."""

import argparse
from hashlib import sha256
from pathlib import Path

from . import run_dep384 as prior
from types import SimpleNamespace
from .run_dep384 import (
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
from law_rag.reasoning.gap390_index import Matcher
from law_rag.reasoning.dep384_index import Isolated, check_permutations
from law_rag.reasoning.gap390_audit import summarize

ARMS = (*prior.ARMS, "general")
LOCK = span.DATA / "exam_gap390_lock.json"


def code():
    folder = Path(__file__).resolve().parents[1]
    files = [
        Path(__file__),
        Path(__file__).with_name("score_gap390.py"),
        *(folder / "law_rag/reasoning").glob("gap390_*.py"),
    ]
    return digest(
        [prior.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}]
    )


class Engine(prior.prior.Engine):
    @property
    def reader(self):
        return (
            self.registry.general if self.arm == "reduced" else self.registry.alignment
        )

    def search(self, q):
        paths, log = super().search(q)
        if log["automatic"] == "disputed":
            return paths, log
        _, _, _, path = self.reader.evaluate(q)
        if path:
            return [*paths, path], dict(log, aligned390=True)
        return paths, dict(log, aligned390=False)

    def decide(self, q, primary, extra):
        check, log = super().decide(q, primary, extra)
        state = self.reader.evaluate(q)[0]
        if state == "conflict":
            return dict(check, state="CONFLICT", review=True), dict(
                log, stop="alignment_conflict"
            )
        return check, log


def previous(root, year):
    lock = core.read(prior.LOCK)
    before = core.checked(
        root / "dep384/normal" / f"dep{year}", lock["predictions"][str(year)]
    )
    if (
        before["year"] != year
        or before["code"] != prior.code()
        or lock["code"] != prior.code()
    ):
        raise ValueError("changed 384 replay")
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
    out = root / "gap390" / ("reverse" if backwards else "normal")
    private(out)
    before = previous(root, year)
    middle = prior.previous(root, year)
    third = prior.prior.previous(root, year)
    ancestor = prior.prior.prior.previous(root, year)
    if (
        before["prior"] != digest(middle)
        or middle["prior"] != digest(third)
        or third["prior"] != digest(ancestor)
    ):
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
        out / f"gap{year}",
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
    folder = root / "gap390"
    pins = {}
    for y in DAYS:
        name = f"gap{y}"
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
        folder / "lock390",
        dict(
            version=390,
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
