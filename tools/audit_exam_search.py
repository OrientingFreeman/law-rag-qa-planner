"""Isolated diagnostic. Retain the court verifier, vary only the supplied search lists."""

import argparse
import json
from collections import Counter
from pathlib import Path

from law_rag.reasoning.auto600 import Reader as Older
from law_rag.reasoning.exam_embeddings import MiniLM, REVISION
from .audit_exam_paths import Reader, delta, flatten
from .embed_passage232 import vectorize
from .measure606 import inputs, infer, score, digest, breakdown, RANKS


def fuse(left, right):
    weights = Counter()
    for branch in (left, right):
        for rank, key in enumerate(branch, 1):
            weights[key] += 1 / (60 + rank)
    return sorted(weights, key=lambda k: (-weights[k], k))[:20]


def dense(reader, packets, model):
    # Batch only documents with the same eligibility. Do not mix exam queries.
    vectors = {}
    ranks = {}
    for _, _, groups in packets:
        for _, group in groups:
            for _, _, q in group:
                keys = sorted(k for k, d in reader.docs.items() if d["day"] <= q.day)
                if q.day not in vectors:
                    titles = [
                        (d["heading"] or d["summary"] or d["body"]).strip() or "판결"
                        for d in (reader.docs[k] for k in keys)
                    ]
                    vectors[q.day] = vectorize(model, titles)
                query = vectorize(model, [q.text])[0]
                sim = dict(zip(keys, vectors[q.day] @ query, strict=True))
                ranks[q.key] = sorted(keys, key=lambda k: (-sim[k], k))[:20]
    return ranks


def replay(root, encoder):
    import onnxruntime, tokenizers, numpy

    reader, packets = inputs(root, Reader)
    old, _ = inputs(root, Older)
    original = {
        q.key: reader.rank(q)
        for _, _, groups in packets
        for _, g in groups
        for _, _, q in g
    }
    if digest(original) != RANKS:
        raise ValueError("changed ranking")
    semantic = dense(reader, packets, MiniLM(encoder))
    hybrid = {key: fuse(r, semantic[key]) for key, r in original.items()}
    arms = {}
    for name, engine, ranks in (
        ("prior600", old, original),
        ("reference", reader, original),
        ("minilm", reader, semantic),
        ("fusion", reader, hybrid),
    ):
        engine.rank = lambda q, index=ranks: list(index[q.key])
        arms[name] = {y: infer(groups, engine) for y, _, groups in packets}
    seal = digest(arms)
    result = {}
    for name, run in arms.items():
        log = {k: v for _, detail in run.values() for k, v in detail.items()}
        result[name] = dict(
            retrieval=breakdown(log, reader),
            scores=score(root, packets, run),
            changes=delta(flatten(arms["reference"]), flatten(run)),
        )
    if digest(arms) != seal:
        raise ValueError("unsealed run")
    return dict(
        seal=seal,
        model=REVISION,
        versions=[onnxruntime.__version__, tokenizers.__version__, numpy.__version__],
        arms=result,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("encoder", type=Path)
    a = p.parse_args()
    print(
        json.dumps(
            replay(a.root, a.encoder), sort_keys=True, indent=2, ensure_ascii=False
        )
    )
