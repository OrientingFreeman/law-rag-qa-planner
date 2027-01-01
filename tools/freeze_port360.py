"""360. Freeze paired full, reduced and standalone replays before reading answer tables."""

import argparse
from dataclasses import replace
from pathlib import Path
from hashlib import sha256

from . import run_port360 as source
from .run_port360 import DAYS, PINS, core, span, digest, private, persist, paper, tasks
from .independent_trial354 import decide
from .index_trial354 import build
from law_rag.reasoning.port360_calendar import stamp
from law_rag.reasoning.trial354_index import Matcher
from law_rag.reasoning.integrated274_proof import validate

LOCK = span.DATA / "exam_port360_lock.json"
ARMS = ("full", "reduced", "standalone")


class DatedEngine(span.SyntaxEngine):
    # Two hand-authored joins become reachable with the corrected edition.
    # Keep them out of the reduced arm. Unknown operators still fail closed.
    def keep(self, q, paths):
        retained = []
        for path in paths:
            if path["method"] not in {"order_and_withdrawal", "opportunity_and_effect"}:
                retained.extend(super().keep(q, [path]))
                continue
            validate(q, path)
            if path.get("request", q.key) != q.key:
                raise ValueError("detached join")
            if "specialized" not in self.excluded:
                retained.append(path)
        return retained


def code():
    return digest(
        [
            source.code(),
            sha256(Path(__file__).read_bytes()).hexdigest(),
            sha256(
                Path(__file__).with_name("score_port360.py").read_bytes()
            ).hexdigest(),
        ]
    )


def conclude(app, q, packet):
    if packet is None:
        return decide(app, q)
    c, log = app.decide(q, packet["primary"], packet["extra"])
    for path in c["proofs"]:
        validate(q, path)
    if c["state"] in {"TRUE", "FALSE"} and (
        q.hold
        or c["review"]
        or {p["truth"] for p in c["proofs"]} != {c["state"] == "TRUE"}
    ):
        raise ValueError("unjustified claim")
    return c, log["stop"]


def projection_groups(rows, day):
    """Use the same effective layout as Query.parse, keeping each dated query intact."""
    for row, (task, group) in zip(rows, tasks(rows, day), strict=True):
        layout, goal = source.base.assignment(row[0], task.layout)
        if any(q.goal != goal for _, _, q in group):
            raise ValueError("projection differs from the isolated task")
        yield replace(task, layout=layout), group


def evaluate(groups, app, answers):
    def infer(q):
        return conclude(app, q, None if answers is None else answers[q.key])

    first = {
        key: infer(q)
        for task, group in reversed(groups)
        for _, key, q in reversed(group)
    }
    records = []
    for task, group in groups:
        checks = []
        for label, key, q in group:
            c, stop = infer(q)
            if first.pop(key) != (c, stop):
                raise ValueError("order-dependent inference")
            checks.append(dict(c, label=label, claim=key, query=q.key, stop=stop))
        answer = span.base.project(task.layout, checks)
        records.append(dict(kind=task.kind, checks=checks, answer=answer))
    return records


def run(folder, pool, root, out, year, backwards=False):
    private(out)
    day = DAYS[year]
    rows = paper(pool, root, year)
    groups = list(projection_groups(rows, day))
    packet = core.read(root / "port" / f"channels{year}")
    if (
        packet["code"] != source.code()
        or packet["day"] != day
        or packet["paper"] != digest(rows)
        or packet["certificates"] != PINS[year]
        or set(packet["answers"]) != {q.key for _, g in groups for _, _, q in g}
    ):
        raise ValueError("unbound integrated channels")
    idx, info = build(folder, pool, root, day, Matcher, backwards)
    if stamp(idx.book, idx.book.current) != packet["info"]:
        raise ValueError("index edition mismatch")
    records = {}
    for name in (reversed(ARMS) if backwards else ARMS):
        app = DatedEngine(idx, span.MASK if name == "reduced" else ())
        records[name] = evaluate(
            groups, app, None if name == "standalone" else packet["answers"]
        )
    persist(
        out / f"port{year}",
        dict(
            code=code(),
            year=year,
            paper=digest(rows),
            channels=digest(packet),
            edition=packet["info"],
            info=info,
            records=records,
        ),
    )


def register(out, other):
    private(out)
    pins = {}
    for year in DAYS:
        name = f"port{year}"
        a, b = out / name, other / name
        result = core.read(a)
        if (
            a.samefile(b)
            or a.read_bytes() != b.read_bytes()
            or result["code"] != code()
            or result["year"] != year
            or set(result["records"]) != set(ARMS)
        ):
            raise ValueError("different replay")
        pins[str(year)] = digest(result)
    persist(
        out / "lock360",
        dict(
            version=360,
            code=code(),
            role="diagnostic",
            predictions=pins,
            prior=digest(core.read(source.previous.LOCK)),
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("folder", "pool", "root", "out"):
        p.add_argument(n, type=Path)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--year", type=int, choices=DAYS)
    group.add_argument("--register", type=Path)
    p.add_argument("--backwards", action="store_true")
    a = p.parse_args()
    if a.register:
        register(a.out, a.register)
    else:
        run(a.folder, a.pool, a.root, a.out, a.year, a.backwards)
