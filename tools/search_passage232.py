"""Build key-free candidate lists from the registered 226 development run."""

import argparse
from pathlib import Path
from . import run_structure226 as base
from .run_structure226 import (
    prior,
    validate,
    truth,
    read,
    checked,
    digest,
    PIN,
    persist,
    private,
    assertions,
)
from .embed_passage232 import Dense
from law_rag.reasoning.passage_rank import Index
from law_rag.reasoning.passage_query import query


def inputs(pool, prev):
    lock = read(base.LOCK)
    if (
        lock != read(prev / "lock226")
        or lock["role"] != "development"
        or lock["code"] != base.code()
    ):
        raise ValueError("unregistered previous predictions")
    for y in prior.YEARS:
        b = read(pool / str(y))
        day = validate(b)
        r = checked(prev / f"structure{y}", lock["predictions"][str(y)])
        if b["year"] != y or r["year"] != y or r["batch"] != digest(b):
            raise ValueError("wrong exam")
        data = dict(assertions(b))
        audit = {a["claim"]: a for a in r["audit"]}
        todo = {}
        for row in r["records"]["226"]:
            for c in row["checks"]:
                if truth(c) is not None:
                    continue
                key = c["claim"]
                d = data[key]
                a = audit[key]
                if a["query"] != digest([d["claim"], d["context"]]):
                    raise ValueError("query drift")
                if a["analysis"]["status"] == "held":
                    continue
                if c.get("review") or c["proofs"] or c["state"] not in ("CONDITIONAL", "UNKNOWN"):
                    raise ValueError("blocked proposition")
                todo[key] = query(d["claim"])
        yield y, day, b, r, todo


def build(folder, pool, court, prev, out):
    private(out)
    docs = checked(court / "court", PIN)
    batches = list(inputs(pool, prev))
    ix = Index(docs, [q for *_, todo in batches for q in todo.values()])
    print("Indexed", len(docs), flush=True)
    dense = Dense(folder, out, docs, [day for y, day, *_ in batches])
    for y, day, b, r, todo in batches:
        results = {}
        for k, q in todo.items():
            ranks = ix.rank(q, day, dense.score(q, day))
            results[k] = dict(query=q.trace(), ranks=ranks)
        persist(
            out / f"search{y}",
            dict(day=day, manifest=digest(read(out / "manifest232")), results=results),
        )
        print(y, len(results), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("folder", "pool", "court", "prev", "out"):
        p.add_argument(n, type=Path)
    build(**vars(p.parse_args()))
