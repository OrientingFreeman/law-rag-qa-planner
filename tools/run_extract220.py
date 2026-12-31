"""Freeze one unchanged baseline and two limited, independently gated model arms."""

import argparse
from pathlib import Path
from collections import Counter
from hashlib import sha256

from . import run_ratio215 as old
from .run_ratio215 import (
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
    Index,
)
from .prepare_extract220 import build, tasks
from .propose_extract220 import VARIANTS, config, unpack
from law_rag.reasoning.extract_local import deterministic
from law_rag.reasoning.extract_verify import inspect, grounding
from law_rag.reasoning.extract_schema import document, parts
from law_rag.reasoning.ratio_scope import citation

STAGES = ("215", *VARIANTS)
LOCK = DATA / "exam_extract220_lock.json"
ROLES = DATA / "exam_extract220_roles.json"
ROLE_PIN = "49e5a2ace6fcc4f8f591366bda21cef78267cdd59268860803dace354d531356"


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("extract_*.py"),
        *(root / "tools").glob("*extract220.py"),
    ]
    return digest([old.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def extract(plan, out):
    queue = tasks(plan)
    records = {"215": {k: deterministic(text, kind) for k, (kind, text) in queue.items()}}
    outputs = {}
    for name in VARIANTS:
        records[name] = {}
        packets = {}
        for k, (kind, text) in queue.items():
            packet = read(out / name / k)
            if set(packet) != {"config", "raw"} or packet["config"] != config(name):
                raise ValueError("unexpected model")
            records[name][k] = unpack(text, kind, packet["raw"])
            packets[k] = digest(packet)
        outputs[name] = digest(packets)
    return dict(records=records, outputs=outputs)


def answer(row, lay, checks):
    result = complete(lay, checks, lay.kind == "single" and "가장" in row[0])
    if result is not None and any(truth(c) is None for c in checks):
        raise ValueError("partial proof")
    return result


def evaluate(batch, previous, pairs, docs, engine):
    if previous["batch"] != digest(batch) or previous["year"] != batch["year"]:
        raise ValueError("batch drift")
    todo = {p["claim"]: p for p in pairs}
    stream = iter(assertions(batch))
    audit = []
    counts = {s: Counter() for s in STAGES}
    records = {s: [] for s in STAGES}
    for row, orig in zip(batch["rows"], previous["records"]["215"], strict=True):
        lay = layout_for(row)
        vectors = {s: [] for s in STAGES}
        for label, c in zip(lay.labels, orig["checks"], strict=True):
            tag, d = next(stream)
            if tag != c["claim"] or label != c["label"]:
                raise ValueError("detached claim")
            p = todo.pop(tag, None)
            if not p:
                for v in vectors.values():
                    v.append(c)
                continue
            if (
                d["claim"] != p["text"]
                or d["context"]
                or c["state"] not in ("UNKNOWN", "CONDITIONAL")
                or c.get("review")
                or c["proofs"]
            ):
                raise ValueError("ineligible claim")
            t = p["text"]
            src = p["source"]
            log = {}
            for s in STAGES:
                a, b = docs[s][digest(t)], docs[s][digest(src["raw"])]
                proofs, why = inspect(engine, src, t, d["context"], a, b)
                counts[s][why] += 1
                log[s] = dict(result=why, paths=digest(proofs))
                # The deterministic role comparison is a diagnostic; A remains 215.
                vectors[s].append(c if s == "215" else merge(c, proofs))
            audit.append(dict(claim=tag, source=digest(src), arms=log))
        for s, v in vectors.items():
            result = answer(row, lay, v)
            if s == "215" and result != orig["answer"]:
                raise ValueError("baseline drift")
            records[s].append(dict(answer=result, checks=v))
    if todo or len(audit) != len(pairs) or next(stream, None):
        raise ValueError("incomplete cohort")
    return dict(
        year=batch["year"], batch=digest(batch), records=records, audit=audit, diagnostics=counts
    )


def capacity(pairs, engine):
    """Bound admissions under ANY role vector, without using exam truth.
    The current proof path admits only one to three premises followed by one effect on both sides.
    Diagnostic only. Never add these paths to a prediction.
    """
    counts = Counter(possible=0)
    reasons = Counter()
    for p in pairs:
        src = p["source"]
        item = grounding(src, engine.tl)
        text = p["text"]
        raw = src["raw"]
        counts["pairs"] += 1
        counts["unique_article"] += bool(citation(engine.tl.docs[item.source], item.number))
        counts["two_claim"] += len(parts(text)) == 2
        counts["two_holding"] += len(parts(raw)) == 2
        if len(parts(text)) != len(parts(raw)) or not 2 <= len(parts(text)) <= 4:
            reasons["arity"] += 1
            continue
        roles = [1] * (len(parts(raw)) - 1) + [2]
        paths, reason = inspect(
            engine, src, text, "", document(text, "claim", roles), document(raw, "holding", roles)
        )
        counts["possible"] += bool(paths)
        reasons[reason] += 1
    return dict(counts=counts, reasons=reasons)


def replay(folder, pool_dir, court, previous, out):
    private(out)
    all_pairs = {}
    plan = build(pool_dir, court, previous, all_pairs=all_pairs)
    checked(out / "plan", digest(plan))
    extraction = extract(plan, out)
    persist(out / "extractions", extraction)
    baseline = read(old.LOCK)
    docs = checked(court / "court", PIN)
    laws = load_cache(folder / "laws", LAW_PIN)
    history = checked(folder / "historical", HISTORY)
    pool = load_pool(pool_dir)
    predictions = {}
    for y in prior.YEARS:
        batch = read(pool_dir / str(y))
        day = validate(batch)
        before = checked(previous / f"ratio{y}", baseline["predictions"][str(y)])
        timeline = Timeline(docs, day, [], pool["warnings"])
        active = [v for v in laws.values() if v["law"] == "001671" and v["day"] <= day]
        latest = max(v["day"] for v in active)
        (edition,) = [v for v in active if v["day"] == latest]
        versions = history + [v for v in active if v["day"] > history[-1]["day"]]
        engine = Index(timeline, versions, Book(edition, day))
        run = evaluate(batch, before, plan["years"][str(y)], extraction["records"], engine)
        run["diagnostics"]["capacity"] = capacity(all_pairs[str(y)], engine)
        persist(out / f"extract{y}", run)
        predictions[str(y)] = digest(run)
        print(y, run["diagnostics"], flush=True)
        del engine, timeline
    lock = dict(
        version=220,
        labels=ROLE_PIN,
        role="development",
        baseline=digest(baseline),
        code=code(),
        plan=digest(plan),
        extractions=digest(extraction),
        models={s: config(s) for s in VARIANTS},
        predictions=predictions,
    )
    persist(out / "lock220", lock)
    return lock


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("folder", "pool_dir", "court", "previous", "out"):
        p.add_argument(n, type=Path)
    replay(**vars(p.parse_args()))
