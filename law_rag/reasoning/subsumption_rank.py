"""Stage 234. Protect the lexical ranking and expand only the tail."""

from .passage_query import concepts, articles, readings
from .passage_rank import fuse


def rank(q, ranks, docs, day):
    bm, dense, old = (ranks[name] for name in ("bm25", "dense", "hybrid"))
    pool = set(bm + dense + old)
    if any(len(v) != len(set(v)) for v in ranks.values()) or any(
        docs[k]["day"] > day for k in pool
    ):
        raise ValueError("invalid dated list")

    def utility(k):
        d = docs[k]
        head = readings(d["issue"] + d["summary"])
        cited = articles(readings(d["articles"]))
        return (
            4 * len(cited.intersection(q.cited))
            + len(cited.intersection(q.related))
            + 2 * len(concepts(head).intersection(q.topics))
            + sum(x in head for x in q.elements)
        )

    legal = sorted(pool, key=lambda k: (-utility(k), k))
    ordered = fuse((bm, 3), (dense, 1), (old, 1), (legal, 2), offset=10)
    # Keep all 20 BM25 candidates, in order. Add up to five unseen authorities.
    return bm + [k for k in ordered if k not in bm][:5]
