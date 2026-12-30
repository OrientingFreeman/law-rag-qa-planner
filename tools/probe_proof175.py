"""Paired, label-free ranking with body-only candidates. Evaluate after every rank is frozen."""

from collections import Counter
from pathlib import Path
import argparse
from .benchmark_authorities import questions, inputs, read, save, digest, DATA
from law_rag.reasoning.exam_grounded_search import LegalIndex


def measure(folder, baseline, last):
    old = read(DATA / "exam_authorities_comparison.json")
    sample = read(last / "sample")
    _, _, search = inputs(folder, baseline, 2020)
    if digest(sample) != old["sample"] or search.index.snapshot != old["snapshot"]:
        raise ValueError("changed task")
    sources, qs = questions(sample, search)
    index = LegalIndex(sources, search.index.day)
    rankings = [index.top(text) for text, _ in qs]
    stamp = digest(rankings)
    stats = {}
    changes = Counter()
    for orders, (_, answer) in zip(rankings, qs, strict=True):
        for method, keys in orders.items():
            s = stats.setdefault(method, Counter())
            s["queries"] += 1
            for n in [1, 5, 10]:
                s[f"top{n}"] += any(sources[k].ref == answer for k in keys[:n])
        a, b = [any(sources[k].ref == answer for k in orders[t][:5]) for t in ("bm25", "scoped")]
        changes["recovered"] += b and not a
        changes["lost"] += a and not b
    if any(stats["bm25"][k] != v for k, v in old["scores"]["lexical"].items()):
        raise ValueError("changed control")
    return dict(
        role="title_to_body",
        sample=digest(sample),
        snapshot=search.index.snapshot,
        rankings=stamp,
        bodies=len(sources),
        scores=stats,
        changes=changes,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("folder", "baseline", "last", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    result = measure(a.folder, a.baseline, a.last)
    f = a.out / "retrieval"
    if f.exists():
        if read(f) != result:
            raise ValueError("changed ranking")
    else:
        save(f, result)
    print(result)
