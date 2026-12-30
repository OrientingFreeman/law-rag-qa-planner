"""Independent retrieval comparison. All 295 queries use the same dated body-only index."""

from collections import Counter, defaultdict
from math import sqrt, log
import argparse
from pathlib import Path
from .benchmark_authorities import inputs, questions, digest, DATA, save, read, ranked
from law_rag.reasoning.exam_retrieval import weighted_vector
from law_rag.reasoning.exam_search import features


class LegalVectors:
    def __init__(self, sources):
        freq = Counter()
        vectors = {}
        for k, u in sorted(sources.items()):
            vectors[k] = features(u.text)
            freq.update(vectors[k].keys())
        self.idf = {k: sqrt(1 + log((1 + len(vectors)) / (1 + n))) for k, n in freq.items()}
        self.postings = defaultdict(list)
        for k, v in vectors.items():
            for term, w in weighted_vector(v, self.idf).items():
                self.postings[term].append((k, w))

    def rank(self, text):
        scores = Counter()
        for term, w in sorted(weighted_vector(features(text), self.idf).items()):
            for k, value in self.postings.get(term, ()):
                scores[k] += w * value
        return ranked(scores, 10)


def rerank(record, concept):
    # Compare the original ten cross-encoder candidates against the legal
    # vector and BM25 order. Model scores are immutable 170 artifacts.
    cross = ranked(record["logits"], 10)
    votes = Counter()
    for channel in (cross, concept, record["lexical"][:10]):
        for rank, key in enumerate(channel):
            votes[key] += 1 / (10 + rank)
    return dict(
        legal_vector=concept,
        legal_fusion=ranked(votes, 10),
        cross=cross,
        mini=record["dense"][:10],
        bm25=record["lexical"][:10],
    )


def compare(folder, baseline, last):
    old = read(DATA / "exam_authorities_comparison.json")
    run = read(last / "retrieved")
    sample = read(last / "sample")
    _, _, search = inputs(folder, baseline, 2020)
    if (
        digest(run) != old["neural_run"]
        or digest(sample) != old["sample"]
        or old["snapshot"] != search.index.snapshot
    ):
        raise ValueError("changed retrieval fixtures")
    sources, qs = questions(sample, search)
    engine = LegalVectors(sources)
    orders = []
    for (text, expected), row in zip(qs, run["rows"], strict=True):
        if (row["query"], row["expected"]) != (text, expected):
            raise ValueError("mispaired retrieval")
        orders.append(rerank(row, engine.rank(text)))
    stats = defaultdict(Counter)
    for (_, ref), r in zip(qs, orders, strict=True):
        for name, order in r.items():
            stats[name]["queries"] += 1
            for n in (1, 5, 10):
                stats[name]["top" + str(n)] += any(sources[k].ref == ref for k in order[:n])
    for name, control in (("bm25", "lexical"), ("mini", "dense"), ("cross", "cross")):
        if any(stats[name][k] != v for k, v in old["scores"][control].items()):
            raise ValueError("control failed")
    return dict(
        sample=digest(sample),
        neural_run=digest(run),
        role="title_to_body",
        snapshot=search.index.snapshot,
        rankings=digest(orders),
        scores=stats,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("folder", "baseline", "last", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    info = compare(a.folder, a.baseline, a.last)
    print(info["scores"])
    path = a.out / "vectors"
    if path.exists():
        if read(path) != info:
            raise ValueError("changed rank")
    else:
        save(path, info)
