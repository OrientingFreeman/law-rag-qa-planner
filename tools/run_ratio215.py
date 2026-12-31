"""Answer-free reconstruction for the two registered development batches."""

import argparse
from pathlib import Path
from collections import Counter
from hashlib import sha256

from . import run_logic210 as base
from .run_logic210 import (
    DATA,
    prior,
    checked,
    read,
    persist,
    private,
    digest,
    truth,
    layout_for,
    complete,
    validate,
    assertions,
    merge,
    Book,
    Timeline,
    load_pool,
    load_cache,
    HISTORY,
    PIN,
    LAW_PIN,
)
from law_rag.reasoning.ratio_review import Index

STAGES = tuple(range(210, 216))
LOCK = DATA / "exam_ratio215_lock.json"


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("ratio_*.py"),
        *(root / "tools").glob("*ratio215.py"),
    ]
    return digest([base.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def evaluate(batch, previous, engine):
    if previous["year"] != batch["year"] or previous["batch"] != digest(batch):
        raise ValueError("different batch")
    trace = {r["reference"]: r for r in previous["audit"]}
    stream = iter(assertions(batch))
    audit = []
    counts = Counter()
    methods = Counter()
    reasons = Counter()
    rows = {str(s): [] for s in STAGES}
    for row, orig in zip(batch["rows"], previous["records"]["210"], strict=True):
        lay = layout_for(row)
        updated = []
        for label, c in zip(lay.labels, orig["checks"], strict=True):
            tag, d = next(stream)
            if tag != c["claim"] or label != c["label"]:
                raise ValueError("detached claim")
            if truth(c) is not None:
                updated.append(c)
                continue
            text, context = d["claim"], d["context"]
            q = digest([text, context])
            if trace[tag]["input"] != q:
                raise ValueError("changed query")
            counts["total"] += 1
            if trace[tag]["held"]:
                counts["held"] += 1
                audit.append(dict(claim=tag, query=q, result="held"))
                updated.append(c)
                continue
            if c.get("review") or c["proofs"] or c["state"] not in ("UNKNOWN", "CONDITIONAL"):
                raise ValueError("blocked input")
            paths, log = engine.inspect(text, context)
            blind, _ = engine.inspect(text, context, limit=0)
            if digest(paths) != digest(blind) or log["query"] != q:
                raise ValueError("candidate ranking affected verdict")
            audit.append(dict(claim=tag, **log))
            result = merge(c, paths)
            updated.append(result)
            counts["searched"] += 1
            counts["retrieved"] += bool(log["candidates"])
            counts["source_pairs"] += len(log["candidates"])
            counts["rule_in_shortlist"] += any(x["rules"] for x in log["candidates"])
            counts["framed"] += bool(log["issue"])
            counts["aligned"] += bool(log["matched"])
            counts["blocked"] += bool(log["blocked"])
            counts["conflicting"] += log["result"] == "counterevidence"
            counts["confirmed"] += truth(result) is not None
            reasons.update(log["differences"])
            methods.update(p["method"] for p in paths)
        for s in STAGES:
            # Extraction and matching are diagnostic only until the countercheck succeeds.
            vector = updated if s >= 214 else orig["checks"]
            answer = complete(lay, vector, lay.kind == "single" and "가장" in row[0])
            if s == 210 and answer != orig["answer"]:
                raise ValueError("baseline changed")
            if answer is not None and any(truth(c) is None for c in vector):
                raise ValueError("incomplete verdict")
            rows[str(s)].append(dict(answer=answer, checks=vector))
    if next(stream, None) or len({r["claim"] for r in audit}) != counts["total"]:
        raise ValueError("audit drift")
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records=rows,
        audit=audit,
        segments=engine.segments,
        diagnostics=dict(counts=counts, methods=methods, differences=reasons, index=engine.stats()),
    )


def replay(folder, pool_dir, court, previous, out):
    private(out)
    baseline = read(base.LOCK)
    if (
        read(previous / "lock210") != baseline
        or baseline["code"] != base.code()
        or baseline["role"] != "development"
    ):
        raise ValueError("invalid baseline")
    docs = checked(court / "court", PIN)
    laws = load_cache(folder / "laws", LAW_PIN)
    history = checked(folder / "historical", HISTORY)
    pool = load_pool(pool_dir)
    predictions = {}
    for y in prior.YEARS:
        batch = read(pool_dir / str(y))
        if batch["year"] != y:
            raise ValueError("wrong year")
        day = validate(batch)
        before = checked(previous / f"logic{y}", baseline["predictions"][str(y)])
        timeline = Timeline(docs, day, [], pool["warnings"])
        active = [v for v in laws.values() if v["law"] == "001671" and v["day"] <= day]
        latest = max(v["day"] for v in active)
        (edition,) = [v for v in active if v["day"] == latest]
        versions = history + [v for v in active if v["day"] > history[-1]["day"]]
        engine = Index(timeline, versions, Book(edition, day))
        run = evaluate(batch, before, engine)
        persist(out / f"ratio{y}", run)
        predictions[str(y)] = digest(run)
        print(y, run["diagnostics"], flush=True)
        del engine, timeline
    lock = dict(
        version=215,
        role="development",
        baseline=digest(baseline),
        code=code(),
        court=PIN,
        history=HISTORY,
        predictions=predictions,
    )
    persist(out / "lock215", lock)
    return lock


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool_dir", "court", "previous", "out"):
        p.add_argument(name, type=Path)
    replay(**vars(p.parse_args()))
