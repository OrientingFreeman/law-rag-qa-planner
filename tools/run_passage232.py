"""Freeze key-free development predictions, including all inherited abstentions."""

import argparse
from pathlib import Path
from hashlib import sha256
from collections import Counter
from . import run_structure226 as base
from .run_structure226 import (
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
from .search_passage232 import inputs
from law_rag.reasoning.passage_review import Review

LOCK = DATA / "exam_passage232_lock.json"
STAGES = ("226", "232")
ARMS = ("bm25", "dense", "hybrid")


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("passage_*.py"),
        *(root / "tools").glob("*passage232.py"),
        root / "law_rag/reasoning/exam_embeddings.py",
    ]
    return digest([base.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def verify(search, manifest, day, todo):
    if (
        search["day"] != day
        or search["manifest"] != digest(manifest)
        or set(search["results"]) != set(todo)
    ):
        raise ValueError("different retrieval population")
    for k, q in todo.items():
        row = search["results"][k]
        ranks = row["ranks"]
        if (
            digest(row["query"]) != digest(q.trace())
            or set(ranks) != set(ARMS)
            or any(len(v) != len(set(v)) or len(v) > 20 for v in ranks.values())
        ):
            raise ValueError("invalid retrieval trace")


def evaluate(batch, before, todo, results, engine):
    original = before["records"]["226"]
    old = {a["claim"]: a["analysis"]["status"] for a in before["audit"]}
    stream = iter(assertions(batch))
    records = []
    counts = Counter()
    methods = Counter()
    log = []
    for row, prev in zip(batch["rows"], original, strict=True):
        layout = layout_for(row)
        checks = []
        for label, c in zip(layout.labels, prev["checks"], strict=True):
            k, d = next(stream)
            if c["claim"] != k or c["label"] != label:
                raise ValueError("misaligned claim")
            checks.append(c)
            if truth(c) is not None:
                continue
            status = old[k]
            audit = {}
            paths = []
            if status != "held":
                q = todo[k]
                ranks = results[k]["ranks"]
                if q.text != d["claim"] or d["context"]:
                    raise ValueError("unbound input")
                audit["identity"] = q.identity
                for arm in ARMS:
                    if not set(ranks[arm]) <= engine.tl.docs.keys():
                        raise ValueError("future source")
                if status == "unmatched":
                    keys = ranks["hybrid"]
                    paths, a = engine.review(q, keys)
                    audit.update(a)
                    if a["candidates"]:
                        counts["with_candidates"] += 1
                    counts["candidate_links"] += len(a["candidates"])
                    status = "blocked" if a["blocked"] else "unmatched"
                    if paths:
                        again, _ = engine.review(q, list(reversed(keys)))
                        if sorted(map(digest, again)) != sorted(map(digest, paths)):
                            raise ValueError("rank dependence")
                        for p in paths:
                            src = p["trace"][0]
                            if (
                                p["query"] != digest([q.text, ""])
                                or src["hash"] != digest(src["evidence"])
                                or any(t["day"] > engine.tl.day for t in p["trace"])
                            ):
                                raise ValueError("unbound authority")
                        checks[-1] = merge(c, paths)
                        if truth(checks[-1]) is None:
                            raise ValueError("ambiguous proof")
                        methods[paths[0]["method"]] += 1
                        status = "proved"
                        counts["linked_multiple_reasons"] += any(
                            sum(t["field"] == "body" for t in p["trace"][0]["evidence"]["spans"])
                            > 1
                            and p["trace"][0]["evidence"]["spans"][1]["field"] == "articles"
                            for p in paths
                        )
                elif status != "veto":
                    raise ValueError("unexpected prior status")
            counts[status] += 1
            log.append(dict(claim=k, status=status, paths=digest(paths), **audit))
        if answer(row, layout, prev["checks"]) != prev["answer"]:
            raise ValueError("baseline drift")
        records.append(dict(answer=answer(row, layout, checks), checks=checks))
    if next(stream, None) or {x["claim"] for x in log if x["status"] != "held"} != set(todo):
        raise ValueError("incomplete review")
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records={"226": original, "232": records},
        audit=log,
        diagnostics=dict(counts=counts, methods=methods),
    )


def replay(folder, pool, court, prev, out):
    private(out)
    docs = checked(court / "court", PIN)
    manifest = read(out / "manifest232")
    laws = load_cache(folder / "laws", LAW_PIN)
    history = checked(folder / "historical", HISTORY)
    history += [v for v in laws.values() if v["law"] == "001671" and v["day"] > history[-1]["day"]]
    warnings = load_pool(pool)["warnings"]
    predictions = {}
    searches = {}
    batches = list(inputs(pool, prev))
    if manifest["court"] != PIN or manifest["dates"] != [day for y, day, *_ in batches]:
        raise ValueError("different index")
    for y, day, b, r, todo in batches:
        search = read(out / f"search{y}")
        verify(search, manifest, day, todo)
        engine = Review(Timeline(docs, day, [], warnings), history)
        run = evaluate(b, r, todo, search["results"], engine)
        predictions[str(y)] = digest(run)
        searches[str(y)] = digest(search)
        print(y, run["diagnostics"], flush=True)
        persist(out / f"passage{y}", run)
        del engine
    lock = dict(
        version=232,
        role="development",
        baseline=digest(read(base.LOCK)),
        code=code(),
        predictions=predictions,
        searches=searches,
        index=digest(manifest),
    )
    persist(out / "lock232", lock)
    return lock


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("folder", "pool", "court", "prev", "out"):
        p.add_argument(n, type=Path)
    replay(**vars(p.parse_args()))
