"""Reconstruct the first loss of each open proposition before trying a new parser."""

from collections import Counter
from .exam_live import digest
from .extract_schema import parts
from .ratio_review import grams
from .ratio_sections import readings


def width(text):
    try:
        return len(parts(text))
    except ValueError:
        return 0


def inspect_loss(text, context, audit, inventory):
    if audit["query"] != digest([text, context]):
        raise ValueError("detached diagnosis")
    if audit["result"] == "held" or audit.get("blocked"):
        return dict(first="held", hits=0, sources=0, pairs=0)
    if audit["result"] != "unmatched":
        raise ValueError("unexpected baseline")
    hits = audit["candidates"]
    raw = []
    for hit in hits:
        for p in inventory[hit["source"]]:
            if p["link"]["document"] != hit["document"] or p["source"] != hit["source"]:
                raise ValueError("source drift")
            raw.append(p["raw"])
    n = width(text)
    words = grams(readings(text))
    overlaps = [len(words & grams(readings(z))) for z in raw]
    strong = [t for t, w in zip(raw, overlaps, strict=True) if w >= 5]
    count = sum(2 <= width(s) <= 12 for s in strong) if not context and 2 <= n <= 12 else 0
    first = next(
        k
        for k, v in (
            ("no_hit", not hits),
            ("unbound", not raw),
            ("context", bool(context)),
            ("single", n == 1),
            ("segmentation", not 2 <= n <= 12),
            ("overlap", not strong),
            ("source_shape", not count),
            ("comparison", True),
        )
        if v
    )
    return dict(
        first=first,
        hits=len(hits),
        sources=len(raw),
        pairs=count,
        segments=n,
        overlap=max(overlaps, default=0),
    )


def summary(log):
    if len({x["claim"] for x in log}) != len(log):
        raise ValueError("repeated claim")
    return dict(
        total=len(log),
        first=Counter(a["loss"]["first"] for a in log),
        pairs=sum(a["loss"]["pairs"] for a in log),
        single_across_all_filters=sum(a["loss"].get("segments") == 1 for a in log),
    )
