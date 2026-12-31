"""Replay 232 with identical sources and freeze three paired, key-free evaluations."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from . import run_passage232 as base
from .run_passage232 import (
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
    inputs,
    verify,
)
from law_rag.reasoning.subsumption_rank import rank
from law_rag.reasoning.subsumption_audit import diagnose
from law_rag.reasoning.subsumption_engine import Engine, CATALOG
from law_rag.reasoning.subsumption_match import match
from law_rag.reasoning.passage_sections import readings

LOCK = DATA / "exam_subsumption238_lock.json"
STAGES = ("232", "hybrid", "bm25", "238")
ARMS = ("hybrid", "bm25", "238")


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("subsumption_*.py"),
        *(root / "tools").glob("*subsumption238.py"),
    ]
    return digest([base.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def check(text, paths, engine):
    drops = 0
    for p in paths:
        src = p["trace"][0]
        if (
            p["query"] != digest([text, ""])
            or src["hash"] != digest(src["frame"])
            or any(t["day"] > engine.tl.day for t in p["trace"])
        ):
            raise ValueError("unbound or future evidence")
        (sc,) = [a for a in CATALOG if a.relation == p["method"]]
        s = readings(text)
        for _, (a, b), _ in p["assertion"]["slots"]:
            if match(s[:a] + s[b:], sc):
                raise ValueError("dropped required element")
            drops += 1
    return drops


def evaluate(batch, before, todo, results, engine):
    original = before["records"]["232"]
    old = {a["claim"]: a for a in before["audit"]}
    stream = iter(assertions(batch))
    records = {s: [] for s in STAGES}
    diag = Counter()
    status = Counter()
    methods = Counter()
    stats = Counter()
    log = []
    for row, prev in zip(batch["rows"], original, strict=True):
        layout = layout_for(row)
        checks = {s: [] for s in STAGES}
        for label, c in zip(layout.labels, prev["checks"], strict=True):
            k, d = next(stream)
            if c["claim"] != k or c["label"] != label:
                raise ValueError("misaligned claim")
            for v in checks.values():
                v.append(c)
            if truth(c) is not None:
                continue
            text = d["claim"]
            diagnostic = diagnose(text, old[k], results.get(k), engine.tl.docs)
            diag[diagnostic["first"]] += 1
            state = old[k]["status"]
            event = dict(claim=k, diagnostic=diagnostic)
            if state == "unmatched":
                if (
                    c.get("review")
                    or c["proofs"]
                    or c["state"] not in ("UNKNOWN", "CONDITIONAL")
                    or d["context"]
                ):
                    raise ValueError("ineligible assertion")
                q = todo[k]
                if q.text != text:
                    raise ValueError("different assertion")
                for s in ARMS:
                    keys = results[k]["ranks"][s]
                    paths, a = engine.review(q, keys)
                    if paths:
                        checks[s][-1] = merge(c, paths)
                        if truth(checks[s][-1]) is None:
                            raise ValueError("ambiguous proof")
                    if s == "238":
                        event.update(analysis=a, paths=digest(paths))
                        stats["candidate_frames"] += a["candidates"]
                        stats["with_frames"] += bool(a["candidates"])
                        state = (
                            "authority_or_history"
                            if a["blocked"]
                            else "unverified" if a["active"] else "no_schema"
                        )
                        if paths:
                            state = "proved"
                            methods[paths[0]["method"]] += 1
                            repeat, _ = engine.review(q, list(reversed(keys)))
                            if digest(repeat) != digest(paths):
                                raise ValueError("rank dependence")
                            stats["slot_deletion_checks"] += check(text, paths, engine)
                            stats["majority"] += any(
                                p["trace"][0]["frame"]["majority"] for p in paths
                            )
            status[state] += 1
            log.append(dict(event, status=state))
        for s, v in checks.items():
            result = answer(row, layout, v)
            if s == "232" and result != prev["answer"]:
                raise ValueError("baseline drift")
            records[s].append(dict(answer=result, checks=v))
    if next(stream, None) or {a["claim"] for a in log} != {
        k for k, a in old.items() if a["status"] != "proved"
    }:
        raise ValueError("incomplete audit")
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records=records,
        audit=log,
        diagnostics=dict(entry=diag, status=status, methods=methods, stats=stats),
    )


def replay(folder, pool, court, run226, prev, out):
    private(out)
    lock = read(base.LOCK)
    if (
        lock != read(prev / "lock232")
        or lock["role"] != "development"
        or lock["code"] != base.code()
        or lock["baseline"] != digest(read(base.base.LOCK))
    ):
        raise ValueError("unregistered baseline")
    manifest = checked(prev / "manifest232", lock["index"])
    docs = checked(court / "court", PIN)
    laws = load_cache(folder / "laws", LAW_PIN)
    history = checked(folder / "historical", HISTORY)
    history += [v for v in laws.values() if v["law"] == "001671" and v["day"] > history[-1]["day"]]
    warnings = load_pool(pool)["warnings"]
    predictions = {}
    searches = {}
    for y, day, b, _, todo in inputs(pool, run226):
        r = checked(prev / f"passage{y}", lock["predictions"][str(y)])
        if r["batch"] != digest(b) or r["year"] != y:
            raise ValueError("different exam")
        search = checked(prev / f"search{y}", lock["searches"][str(y)])
        verify(search, manifest, day, todo)
        for k, q in todo.items():
            ranks = search["results"][k]["ranks"]
            ranks["238"] = rank(q, ranks, docs, day)
        engine = Engine(Timeline(docs, day, [], warnings), history)
        run = evaluate(b, r, todo, search["results"], engine)
        predictions[str(y)] = digest(run)
        searches[str(y)] = digest(search)
        print(y, run["diagnostics"], flush=True)
        persist(out / f"search{y}", search)
        persist(out / f"subsumption{y}", run)
        del engine
    result = dict(
        version=238,
        role="development",
        baseline=digest(lock),
        code=code(),
        predictions=predictions,
        searches=searches,
    )
    persist(out / "lock238", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("folder", "pool", "court", "run226", "prev", "out"):
        p.add_argument(n, type=Path)
    replay(**vars(p.parse_args()))
