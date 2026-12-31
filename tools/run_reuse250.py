"""Freeze complete development vectors before using scoring material."""

import argparse
from collections import Counter
from pathlib import Path
from hashlib import sha256
from . import run_compound244 as base
from .run_compound244 import (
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
from law_rag.reasoning.compound_sources import Book

from .rank_reuse250 import REVISION, LOCK as SEARCH
from law_rag.reasoning.reuse_rules import Registry
from law_rag.reasoning.reuse_crosscheck import inspect
from law_rag.reasoning.reuse_probes import probes
from law_rag.reasoning.reuse_audit import audit
from law_rag.reasoning.subsumption_engine import Engine
from law_rag.reasoning.passage_query import query

LOCK = DATA / "exam_reuse250_lock.json"
STAGES = ("244", "250")


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("reuse_*.py"),
        *(root / "tools").glob("*reuse250.py"),
    ]
    return digest([base.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def validate_rank(rank, batch, search, book):
    if (
        rank["model"] != REVISION
        or rank["year"] != batch["year"]
        or rank["batch"] != digest(batch)
        or rank["source"] != digest(read(SEARCH))
        or search["day"] != book.day
    ):
        raise ValueError("wrong retrieval source")
    expected = {}
    for k, d in assertions(batch):
        if k not in search["results"]:
            continue
        ident = digest(d["claim"])
        item = search["results"][k]
        if d["context"] or ident in expected or item["query"]["identity"] != ident:
            raise ValueError("wrong claim")
        expected[ident] = item["ranks"]
    if len(expected) != len(search["results"]) or expected.keys() != rank["ranks"].keys():
        raise ValueError("different ranking cohort")
    for ident, original in expected.items():
        ranks = rank["ranks"][ident]
        pool = set(original["bm25"] + original["dense"])
        if (
            any(book.tl.docs[k]["day"] > book.day for k in pool)
            or set(ranks) != set(original) | {"legal", "fusion"}
            or any(original[k] != ranks[k] for k in original)
            or any(
                len(ranks[k]) != len(set(ranks[k]))
                or len(ranks[k]) != min(20, len(pool))
                or not set(ranks[k]) <= pool
                for k in ("legal", "fusion")
            )
        ):
            raise ValueError("invalid rerank")


def eligible(c, d, state):
    if state == "held":
        return False
    if (
        state != "no_schema"
        or c.get("review")
        or c["proofs"]
        or c["state"] not in ("CONDITIONAL", "UNKNOWN")
        or d["context"]
    ):
        raise ValueError("ineligible assertion")
    return True


def run(batch, before, book, ranks, sources):
    old = {a["claim"]: a["status"] for a in before["audit"] if a["status"] in ("held", "no_schema")}
    registry = Registry(book)
    engine = Engine(book.tl, book.history)
    original = before["records"]["244"]
    stream = iter(assertions(batch))
    current = []
    log = []
    seeds = []
    matched = Counter()
    automatic = Counter()
    tested = set()
    for row, prev in zip(batch["rows"], original, strict=True):
        layout = layout_for(row)
        checks = []
        for label, c in zip(layout.labels, prev["checks"], strict=True):
            k, d = next(stream)
            if c["claim"] != k or c["label"] != label:
                raise ValueError("misaligned assertion")
            checks.append(c)
            text = d["claim"]
            # Evaluate every ranked claim afresh without the previous verdict.
            alternatives = {}
            exact = [] if d["context"] else registry.prove(text)
            if exact:
                automatic["matched"] += 1
                if truth(c) is not None:
                    automatic["agreed" if exact[0]["truth"] == truth(c) else "disagreed"] += 1
            if digest(text) in ranks:
                q = query(text)
                tested.add(q.identity)
                ranking = ranks[q.identity]
                for name, keys in ranking.items():
                    paths, _ = engine.review(q, keys)
                    if paths:
                        matched[name] += 1
                        alternatives[name] = paths
                if "bm25" in alternatives:
                    seeds.append((text, ranking["bm25"], alternatives["bm25"][0]))
            if truth(c) is not None:
                continue
            state = old[k]
            if eligible(c, d, state):
                paths = list(exact)
                # Reranking may surface a missing frame, never suppress contrary evidence.
                if digest(text) in ranks:
                    pool = sorted(set().union(*ranking.values()))
                    found, stats = engine.review(q, pool)
                    if stats["blocked"]:
                        paths = []
                    else:
                        paths += found
                if paths and len({p["truth"] for p in paths}) == 1:
                    if any(
                        p["query"] != digest([text, ""])
                        or any(t["day"] > book.day for t in p["trace"])
                        for p in paths
                    ):
                        raise ValueError("unbound proof")
                    checks[-1] = merge(c, paths)
                    if truth(checks[-1]) is None:
                        raise ValueError("merge failed")
                    state = "proved"
            log.append(dict(claim=k, status=state))
        if answer(row, layout, prev["checks"]) != prev["answer"]:
            raise ValueError("baseline drift")
        current.append(dict(answer=answer(row, layout, checks), checks=checks))
    if next(stream, None) or len(log) != len(old) or {r["claim"] for r in log} != set(old):
        raise ValueError("audit incomplete")
    if tested != ranks.keys():
        raise ValueError("unexamined ranking")
    diagnostics = dict(
        automatic=automatic,
        sources=inspect(registry, sources),
        standalone=matched,
        perturbations=probes(engine, seeds),
        status=Counter(a["status"] for a in log),
    )
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records={"244": original, "250": current},
        audit=log,
        diagnostics=diagnostics,
    )


def replay(folder, pool, court, search, prev, out, notes=None):
    private(out)
    lock = read(base.LOCK)
    if (
        tuple(prior.YEARS) != (2019, 2020)
        or lock != read(prev / "lock244")
        or lock["role"] != "development"
        or lock["code"] != base.code()
        or lock["baseline"] != digest(read(base.base.LOCK))
    ):
        raise ValueError("invalid baseline")
    docs = checked(court / "court", PIN)
    extra = checked(prev / "supplement", SUPPLEMENT)
    if docs.keys() & extra.keys():
        raise ValueError("duplicate supplement")
    docs.update(extra)
    laws = load_cache(folder / "laws", LAW_PIN)
    history = checked(folder / "historical", HISTORY)
    history += [v for v in laws.values() if v["law"] == "001671" and v["day"] > history[-1]["day"]]
    warnings = load_pool(pool)["warnings"]
    predictions = {}
    rankings = {}
    claims = []
    for y in prior.YEARS:
        batch = read(pool / str(y))
        day = validate(batch)
        previous = checked(prev / f"compound{y}", lock["predictions"][str(y)])
        if batch["year"] != y or previous["batch"] != digest(batch) or previous["year"] != y:
            raise ValueError("wrong exam")
        claims.extend(d["claim"] for k, d in assertions(batch))
        book = Book(Timeline(docs, day, [], warnings), history)
        rank = read(out / f"rank{y}")
        validate_rank(
            rank, batch, checked(search / f"search{y}", read(SEARCH)["searches"][str(y)]), book
        )
        rankings[str(y)] = digest(rank)
        sources = read(notes / str(y)) if notes else []
        r = run(batch, previous, book, rank["ranks"], sources)
        predictions[str(y)] = digest(r)
        print(y, r["diagnostics"], flush=True)
        persist(out / f"reuse{y}", r)
        del book
    result = dict(
        version=250,
        role="development",
        baseline=digest(lock),
        code=code(),
        predictions=predictions,
        supplement=SUPPLEMENT,
        rankings=rankings,
        audit=audit(claims),
    )
    persist(out / "lock250", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool", "court", "search", "prev", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--notes", type=Path)
    replay(**vars(p.parse_args()))
