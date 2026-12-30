"""Evaluate retrieval in isolation. Docket identity is never passed to the ranker."""

from collections import Counter
from pathlib import Path
import argparse
from .benchmark_authorities import questions, inputs, digest, read, save, ranked, DATA, PAIR, DENSE
from law_rag.reasoning.exam_issue_retry import IssueSearch, distinct


def compare(search, rows, run):
    if digest(rows) != read(DATA / "exam_transfer162_probe.json")["sample"]:
        raise ValueError("different source queries")
    sources, queries = questions(rows, search)
    if run["snapshot"] != search.index.snapshot or run["pair"] != PAIR or run["dense"] != DENSE:
        raise ValueError("unpaired retrieval")
    index = IssueSearch(sources, search.index.day)
    scores = {}
    changes = Counter()
    provenance = []
    for (q, ref), r in zip(queries, run["rows"], strict=True):
        if (r["query"], r["expected"]) != (q, ref) or set(r["logits"]) != set(r["pool"]):
            raise ValueError("changed query")
        result = index.search(q, allow_refs=False)
        initial = [h["id"] for h in result["initial"]]
        retried = [h["id"] for h in result["ranking"]]
        orders = {k: r[k] for k in ("before", "lexical", "dense", "pool")}
        orders.update(cross=ranked(r["logits"], 10), initial=initial, retried=retried)
        combined = Counter()
        for tag, weight in (
            ("before", 1),
            ("lexical", 1),
            ("dense", 0.45),
            ("cross", 0.65),
            ("retried", 1),
        ):
            for i, k in enumerate(orders[tag]):
                combined[k] += weight / (6 + i)
        orders["fusion"] = distinct(ranked(combined, len(combined)), sources, 5)
        hits = {}
        for name, order in orders.items():
            c = scores.setdefault(name, Counter())
            c["queries"] += 1
            for n in (1, 5):
                hit = any(sources[k].ref == ref for k in order[:n])
                c[f"top{n}"] += hit
            hits[name] = hit
        for a, z in (("before", "retried"), ("initial", "retried"), ("before", "fusion")):
            changes[f"{a}_to_{z}_won"] += int(not hits[a] and hits[z])
            changes[f"{a}_to_{z}_lost"] += int(hits[a] and not hits[z])
        provenance.append([digest(q), orders])
    if scores["before"] != read(DATA / "exam_readiness_probe.json")["issue_to_body"]:
        raise ValueError("different original benchmark")
    return dict(
        sample=digest(rows),
        snapshot=search.index.snapshot,
        role="title_to_body",
        neural_run=digest(run),
        predictions=digest(provenance),
        scores=scores,
        changes=changes,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "baseline", "out"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    _, _, s = inputs(a.folder, a.baseline, 2020)
    r = compare(s, read(a.out / "sample"), read(a.out / "retrieved"))
    path = a.out / "comparison"
    if path.exists():
        if read(path) != r:
            raise ValueError("different rankings")
    else:
        save(path, r)
    print(r)
