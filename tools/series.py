"""Cumulative, source-locked replay over the five affected 486 routes.

Run inference in both directions, seal hashes locally, then run grade separately.
"""

from collections import Counter
from pathlib import Path
from functools import lru_cache
import json, sys
from law_rag.reasoning.series import Reader, releases, digest, surface
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from . import run_issue486 as base
from .score_port360 import summarize, batch, key_marks

HERE = Path(__file__).resolve().parents[1]
DATA = HERE / "evaluation/datasets"
MANIFEST = DATA / "exam_series_sources.json"
ARMS = ("full", "isolated", "general", "standalone", "augmented", "reduced")


def read(p):
    return json.loads(p.read_bytes())


def write(p, d):
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(json.dumps(d, ensure_ascii=False, sort_keys=True) + "\n")


def code(stage):
    paths = [
        Path(__file__),
        Path(__file__).with_name("series_sources.py"),
        HERE / "law_rag/reasoning/series.py",
        *[Path(m.__file__) for m in releases(stage)],
    ]
    return digest(
        [
            base.code(),
            digest(read(MANIFEST)),
            [(p.name, digest(p.read_text())) for p in paths],
        ]
    )


class Archive:
    def __init__(self, root, y):
        self.folder = root / "series" / str(y)
        db = base.core.checked(self.folder / "manifest", read(MANIFEST)[str(y)])
        self.day = db["day"]
        if self.day != base.DAYS[y]:
            raise ValueError("wrong day")
        self.laws = db["laws"]
        self.docs = db["cases"]

    @lru_cache(maxsize=256)
    def case(self, key):
        if key in self.docs:
            return base.core.checked(self.folder / key, self.docs[key])


def overlay(q, c, state, p):
    # Read only this proposition's frozen decision. Keep all review stops.
    if c["query"] != q.key:
        raise ValueError("changed query")
    if not p and state != "conflict":
        return c
    if p:
        validate(q, p)
        if p["request"] != q.key:
            raise ValueError("changed request")
    if state == "conflict" or (
        c["state"] in ("TRUE", "FALSE") and p["truth"] != (c["state"] == "TRUE")
    ):
        return dict(
            c,
            state="CONFLICT",
            stop="conflict",
            review=True,
            proofs=c["proofs"] + ([p] if p else []),
        )
    if c["review"] or c["state"] != "UNKNOWN" or c["stop"] != "unresolved":
        return c
    return dict(c, state="TRUE" if p["truth"] else "FALSE", stop="proved", proofs=[p])


def run(groups, original, db, stage, backwards):
    readers = {mode: Reader(db, stage, mode) for mode in (False, True)}

    def order(seq):
        return reversed(seq) if backwards else iter(seq)

    answers = {}
    counters = Counter()
    for task, g in order(groups):
        for _, key, q in order(g):
            for mode, reader in readers.items():
                state, _, _, p = reader.evaluate(q)
                answers[key, mode] = (state, p)
                if not mode:
                    counters[state] += 1
    records = {}
    for arm in ARMS:
        result = []
        for (task, g), prior in zip(groups, original[arm], strict=True):
            checks = []
            for (_, key, q), c in zip(g, prior["checks"], strict=True):
                if key != c["claim"]:
                    raise ValueError("changed claim")
                checks.append(
                    overlay(q, c, *answers[key, arm in ("general", "reduced")])
                )
            result.append(
                dict(
                    kind=task.kind,
                    checks=checks,
                    answer=base.span.base.project(task.layout, checks),
                )
            )
        records[arm] = result
    return dict(records=records, diagnostics=counters)


def probes(db, stage):
    reader = Reader(db, stage)
    result = Counter()
    for m in releases(stage):
        for prefix, a, b, old, new in m.PROBES:
            s = surface(prefix)
            if old not in s:
                raise ValueError("missing mutation")

            def check(t):
                p = reader.evaluate(Query(t, db.day))[-1]
                return p and p["truth"]

            x, y = check(s + a), check(s + b)
            if x is None or y is None or x == y:
                raise ValueError(("unverified pair", s, x, y))
            for t in (s.replace(old, new) + a, "예외적으로" + s + b):
                if check(t) is not None:
                    raise ValueError(("guard leak", t))
            result["opposite"] += 2
            result["held"] += 2
    return result


def path(n):
    return DATA / f"exam_series_{n}.json"


def source(root, y):
    lock = read(base.LOCK)
    if lock["code"] != base.code():
        raise ValueError("changed 486")
    return base.core.checked(
        root / f"issue486/normal/issue{y}", lock["predictions"][str(y)]
    )


def prior(stage):
    return digest(read(path(stage - 6) if stage > 492 else base.LOCK))


def predict(pool, root, stage):
    folder = root / "series" / str(stage)
    lock = dict(stage=stage, code=code(stage), prior=prior(stage), years={})
    for y, day in base.DAYS.items():
        db = Archive(root, y)
        rows = base.paper(pool, root, y)
        old = source(root, y)
        if digest(rows) != old["paper"]:
            raise ValueError("changed paper")
        groups = list(base.projection_groups(rows, day))
        forward = run(groups, old["records"], db, stage, False)
        if digest(forward) != digest(run(groups, old["records"], db, stage, True)):
            raise ValueError("order drift")
        if y == 2014:
            lock["probes"] = probes(db, stage)
        write(folder / str(y), forward)
        lock["years"][str(y)] = digest(forward)
    if lock["code"] != code(stage):
        raise ValueError("source drift")
    write(folder / "seal", lock)
    print("sealed", stage, digest(lock), flush=True)


def grade(folder, pool, root, stage):
    out = root / "series" / str(stage)
    lock = read(out / "seal")
    if (
        lock["stage"] != stage
        or lock["code"] != code(stage)
        or lock["prior"] != prior(stage)
    ):
        raise ValueError("changed seal")
    report = {}
    for y, day in base.DAYS.items():
        v = base.core.checked(out / str(y), lock["years"][str(y)])
        rows = base.paper(pool, root, y)
        orig = source(root, y)
        if digest(rows) != orig["paper"]:
            raise ValueError("changed paper")
        groups = list(base.projection_groups(rows, day))
        raw = (root / "2014.html" if y == 2014 else folder / f"{y}.html").read_bytes()
        keys = key_marks(raw, len(rows))
        before = (
            orig
            if stage == 492
            else base.core.checked(
                root / "series" / str(stage - 6) / str(y),
                read(path(stage - 6))["seal"]["years"][str(y)],
            )
        )
        scores = {}
        for arm, records in v["records"].items():
            r = summarize(rows, groups, records, keys)
            delta = Counter()
            for a, b in zip(
                base.span.flatten(before["records"][arm]),
                base.span.flatten(records),
                strict=True,
            ):
                if a["claim"] != b["claim"]:
                    raise ValueError("changed comparison")
                if a["state"] != b["state"]:
                    delta[a["state"] + "->" + b["state"]] += 1
            scores[arm] = [
                r["correct"],
                r["answered"],
                r["confirmed"],
                r["agreement"]["correct"],
                r["agreement"]["compared"],
                r["conflicts"],
                delta,
            ]
            if arm == "full":
                distance = r["unresolved_per_question"]
        report[y] = dict(scores=scores, distance=distance, reader=v["diagnostics"])
        print(y, scores["full"], distance)
    write(path(stage), dict(seal=lock, report=report))


if __name__ == "__main__":
    mode, folder, pool, root, n = sys.argv[1:]
    if mode == "predict":
        predict(Path(pool), Path(root), int(n))
    elif mode == "grade":
        grade(Path(folder), Path(pool), Path(root), int(n))
    else:
        raise ValueError(mode)
