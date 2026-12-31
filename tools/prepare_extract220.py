"""Build a key-free pilot from 215's development cohort before loading either model."""

import argparse
from collections import Counter
from pathlib import Path
from . import run_ratio215 as old
from .run_ratio215 import (
    checked,
    read,
    digest,
    prior,
    truth,
    validate,
    assertions,
    PIN,
    private,
    persist,
)
from law_rag.reasoning.ratio_sections import reasons, sections, readings, bind
from law_rag.reasoning.ratio_review import grams
from law_rag.reasoning.exam_doctrine import FACT, DANGER, BACK
from law_rag.reasoning.extract_schema import parts, CONTROLS
from law_rag.reasoning.extract_local import prompt

PER_YEAR = 3


def source_rows(k, d):
    b = reasons(d)
    if not b:
        return
    for n, raw in sections(d["summary"]):
        s = readings(raw)
        if not 24 <= len(s) <= 400 or DANGER.search(s) or FACT.search(s) or BACK.search(s):
            continue
        if item := bind(k, d, n, s, s, b):
            yield dict(source=k, number=n, raw=raw, link=item.trace())


def usable(text):
    try:
        prompt(text)
        return 2 <= len(parts(text)) <= 12
    except ValueError:
        return False


def candidates(batch, run):
    if run["batch"] != digest(batch) or batch["year"] != run["year"]:
        raise ValueError("batch drift")
    data = dict(assertions(batch))
    trace = {d["claim"]: d for d in run["audit"]}
    for row in run["records"]["215"]:
        for c in row["checks"]:
            if truth(c) is not None:
                continue
            tag = c["claim"]
            a = trace[tag]
            d = data[tag]
            if a["query"] != digest([d["claim"], d["context"]]):
                raise ValueError("query drift")
            if a["result"] == "unmatched" and not a.get("blocked"):
                yield tag, d, a["candidates"]


def build(pool_dir, court, prev, *, all_pairs=None):
    baseline = read(old.LOCK)
    if read(prev / "lock215") != baseline or baseline["code"] != old.code():
        raise ValueError("unregistered 215")
    docs = checked(court / "court", PIN)
    cache = {}
    years = {}
    stats = Counter()
    for y in prior.YEARS:
        batch = read(pool_dir / str(y))
        day = validate(batch)
        if batch["year"] != y:
            raise ValueError("year drift")
        run = checked(prev / f"ratio{y}", baseline["predictions"][str(y)])
        pairs = []
        for tag, d, hits in candidates(batch, run):
            stats["eligible"] += 1
            text = d["claim"]
            words = grams(readings(text))
            for hit in hits:
                k = hit["source"]
                doc = docs[k]
                if doc["day"] > day or hit["document"] != digest(doc):
                    raise ValueError("unregistered document")
                if k not in cache:
                    cache[k] = list(source_rows(k, doc))
                for src in cache[k]:
                    shared = len(words & grams(readings(src["raw"])))
                    if d["context"] or shared < 5 or not usable(text) or not usable(src["raw"]):
                        continue
                    pairs.append(dict(claim=tag, text=text, source=src, shared=shared))
        if all_pairs is not None:
            all_pairs[str(y)] = pairs
        selected = []
        claims = set()
        used = set()
        for p in sorted(pairs, key=lambda p: (-p["shared"], digest(p))):
            k = p["source"]["source"]
            if p["claim"] not in claims and k not in used:
                selected.append(p)
                claims.add(p["claim"])
                used.add(k)
            if len(selected) == PER_YEAR:
                break
        years[str(y)] = selected
        stats["pairs"] += len(pairs)
    stats.update(documents=len(cache), located=sum(map(len, cache.values())))
    return dict(baseline=digest(baseline), stats=stats, inventory=cache, years=years)


def tasks(plan):
    queue = {}
    for t, _ in CONTROLS:
        queue[digest(t)] = ("control", t)
    for pairs in plan["years"].values():
        for p in pairs:
            for kind, text in (("claim", p["text"]), ("holding", p["source"]["raw"])):
                if digest(text) in queue and queue[digest(text)][0] != kind:
                    raise ValueError("mixed origin")
                queue[digest(text)] = (kind, text)
    return queue


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("pool_dir", "court", "prev", "out"):
        p.add_argument(n, type=Path)
    a = p.parse_args()
    private(a.out)
    plan = build(a.pool_dir, a.court, a.prev)
    print(plan["stats"], len(tasks(plan)))
    persist(a.out / "plan", plan)
