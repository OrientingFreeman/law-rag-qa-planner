"""Freeze complete development vectors before using scoring material."""

import argparse
from collections import Counter
from pathlib import Path
from hashlib import sha256
from . import run_subsumption238 as base
from .run_subsumption238 import (
    prior,
    checked,
    read,
    private,
    persist,
    digest,
    truth,
    merge,
    answer,
    layout_for,
    assertions,
    DATA,
    PIN,
    LAW_PIN,
    HISTORY,
    load_pool,
    load_cache,
    Timeline,
)
from .run_structure226 import validate
from .prepare_compound244 import PIN as SUPPLEMENT
from law_rag.reasoning.compound_review import evaluate
from law_rag.reasoning.compound_history import enactment
from law_rag.reasoning.compound_sources import Book

LOCK = DATA / "exam_compound244_lock.json"
STAGES = ("238", "242", "244")


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("compound_*.py"),
        *(root / "tools").glob("*compound244.py"),
    ]
    return digest([base.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def verify(paths, text, day):
    for p in paths:
        refs = p["trace"]
        slots = p["derivation"]["trace"]
        if (
            p["query"] != digest([text, ""])
            or p["derivation"]["truth"] != p["truth"]
            or p["derivation"]["formula"] != digest(p["tree"])
            or any(r["day"] > day for r in refs)
            or {digest(r) for r in refs} != {i for slot in slots.values() for i in slot["evidence"]}
            or not slots
            or any(not slot["evidence"] for slot in slots.values())
        ):
            raise ValueError("unbound branch")


def run(batch, before, book, archive):
    stream = iter(assertions(batch))
    original = before["records"]["238"]
    old = {a["claim"]: a["status"] for a in before["audit"] if a["status"] != "proved"}
    records = {s: [] for s in STAGES}
    status = Counter()
    methods = Counter()
    entry = Counter()
    log = []
    for row, prev in zip(batch["rows"], original, strict=True):
        layout = layout_for(row)
        checks = {s: [] for s in STAGES}
        for label, c in zip(layout.labels, prev["checks"], strict=True):
            k, d = next(stream)
            if c["claim"] != k or c["label"] != label:
                raise ValueError("misaligned proposition")
            for v in checks.values():
                v.append(c)
            if truth(c) is not None:
                continue
            text = d["claim"]
            state = old[k]
            entry[state] += 1
            if state != "held" and (
                c.get("review")
                or c["proofs"]
                or c["state"] not in ("UNKNOWN", "CONDITIONAL")
                or d["context"]
            ):
                raise ValueError("blocked proposition")
            paths = evaluate(book, text, archive, state)
            for stage, proofs in zip(STAGES[1:], paths, strict=True):
                if not proofs:
                    continue
                verify(proofs, text, book.day)
                checks[stage][-1] = merge(c, proofs)
                if truth(checks[stage][-1]) is None:
                    raise ValueError("conflict")
            if paths[1]:
                methods[paths[1][0]["method"]] += 1
                state = "joined" if paths[0] else "history"
            status[state] += 1
            log.append(dict(claim=k, prior=old[k], status=state, paths=digest(paths)))
        for s, v in checks.items():
            result = answer(row, layout, v)
            if s == "238" and result != prev["answer"]:
                raise ValueError("baseline drift")
            records[s].append(dict(answer=result, checks=v))
    if next(stream, None) or len(log) != len(old) or {a["claim"] for a in log} != set(old):
        raise ValueError("incomplete audit")
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records=records,
        audit=log,
        diagnostics=dict(entry=entry, status=status, methods=methods),
    )


def replay(folder, pool, court, prev, out):
    private(out)
    lock = read(base.LOCK)
    if (
        lock != read(prev / "lock238")
        or lock["role"] != "development"
        or lock["code"] != base.code()
        or lock["baseline"] != digest(read(base.base.LOCK))
    ):
        raise ValueError("invalid baseline")
    docs = checked(court / "court", PIN)
    extra = checked(out / "supplement", SUPPLEMENT)
    if docs.keys() & extra.keys():
        raise ValueError("duplicate supplement")
    docs.update(extra)
    laws = load_cache(folder / "laws", LAW_PIN)
    history = checked(folder / "historical", HISTORY)
    history += [v for v in laws.values() if v["law"] == "001671" and v["day"] > history[-1]["day"]]
    warnings = load_pool(pool)["warnings"]
    archive = enactment(folder / "archive")
    predictions = {}
    for y in prior.YEARS:
        batch = read(pool / str(y))
        day = validate(batch)
        previous = checked(prev / f"subsumption{y}", lock["predictions"][str(y)])
        if batch["year"] != y or previous["batch"] != digest(batch) or previous["year"] != y:
            raise ValueError("wrong exam")
        book = Book(Timeline(docs, day, [], warnings), history)
        r = run(batch, previous, book, archive)
        predictions[str(y)] = digest(r)
        print(y, r["diagnostics"], flush=True)
        persist(out / f"compound{y}", r)
        del book
    result = dict(
        version=244,
        role="development",
        baseline=digest(lock),
        code=code(),
        predictions=predictions,
        archive=digest(archive),
        supplement=SUPPLEMENT,
    )
    persist(out / "lock244", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool", "court", "prev", "out"):
        parser.add_argument(name, type=Path)
    replay(**vars(parser.parse_args()))
