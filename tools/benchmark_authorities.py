"""Paired title-to-body retrieval on the original out-of-register sample."""

from pathlib import Path
from types import SimpleNamespace
from dataclasses import replace
from collections import Counter
import argparse, re
from .collect_readiness import inputs, read, save, DATA, digest
from .probe_readiness import probe
from law_rag.reasoning.exam_multisearch import MultiSearch, search_form
from law_rag.reasoning.exam_hybrid import BM25, matrix
from law_rag.reasoning.exam_pair_rank import PairModel, FILES as PAIR
from law_rag.reasoning.exam_embeddings import MiniLM, FILES as DENSE


def questions(rows, search):
    idx = search.index
    sources = {k: replace(idx.units[k], title="") for k in sorted(search.by_kind["case"])}
    queries = []
    for row in rows:
        matches = [
            k
            for k in idx.by_ref[row["docket"]]
            if k in sources
            and any(
                e.span.kind == "principle"
                and idx.verify(k, e) == row["source"]
                and digest([e.span.fingerprint, row["claim"]]) == row["id"]
                for e in idx.entries[k]
            )
        ]
        if not matches:
            raise ValueError("unbound sample")
        u = idx.units[min(matches, key=digest)]
        text = re.sub(r"[(（][^()（）]*(?:소극|적극)[^()（）]*[)）]", "", u.title)
        query = search_form(text)
        if len(query) >= 6 and query not in search_form(u.text):
            queries.append((text, u.ref))
    return sources, queries


def ranked(scores, n):
    return sorted(scores, key=lambda k: (-scores[k], k))[:n]


def infer(folder, baseline, out):
    sample = out / "sample"
    if not sample.exists():
        save(sample, probe(folder, baseline, True))
    rows = read(sample)
    if digest(rows) != read(DATA / "exam_transfer162_probe.json")["sample"]:
        raise ValueError("different population")
    _, _, search = inputs(folder, baseline, 2020)
    sources, queries = questions(rows, search)
    print("bodies", len(sources), "queries", len(queries), flush=True)
    engine = SimpleNamespace(day=search.index.day, changed=set(), sources=sources)
    ms = MultiSearch(engine)
    bodies = {k: u.text for k, u in sources.items()}
    bm = BM25(bodies)
    encoder = MiniLM(folder / "mini")
    keys = list(bodies)
    vectors = matrix(list(bodies.values()), encoder, out / "documents.npz")
    targets = matrix([q for q, _ in queries], encoder, out / "queries.npz")
    model = PairModel(folder / "rerank")
    rows = []
    for i, ((q, expected), vector) in enumerate(zip(queries, targets, strict=True)):
        scores = bm.rank(q)
        lexical = ranked(scores, 20)
        dense = ranked(dict(zip(keys, (vectors @ vector).tolist(), strict=True)), 20)
        before = ms.rank(search_form(q), 20)
        fusion = Counter()
        for order in (before, lexical, dense):
            for rank, k in enumerate(order):
                fusion[k] += 1 / (rank + 12)
        pool = ranked(fusion, 10)
        pairs = [(q, bodies[k]) for k in pool]
        logits = dict(zip(pool, model.score(pairs), strict=True))
        rows.append(
            dict(
                query=q,
                expected=expected,
                before=before,
                lexical=lexical,
                dense=dense,
                pool=pool,
                logits=logits,
            )
        )
        if i % 25 == 0:
            print(i, flush=True)
    save(out / "retrieved", dict(snapshot=search.index.snapshot, rows=rows, dense=DENSE, pair=PAIR))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("folder", "baseline", "out"):
        p.add_argument(arg, type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    infer(a.folder, a.baseline, a.out)
