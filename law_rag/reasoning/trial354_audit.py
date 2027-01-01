"""352. Inspect the frozen complete-retrieval failures only after prediction."""

from .exam_live import digest
from .auto298_text import paragraphs
from .span348_audit import locate
from .link334_audit import sources
from .link334_search import grams
from .scope338_audit import profile


def inspect_span(index, q, key):
    doc = index.supplement.docs.get(key) or index.book.tl.docs.get(key)
    if not doc:
        return locate(index, q, key)
    if doc["day"] > q.day:
        raise ValueError("future judgment")
    if doc["ref"] in index.supplement.held or key in index.book.alerts:
        return dict(role="review")
    candidates = []
    terms = grams(q.text)
    for p in paragraphs(doc):
        raw = doc["body"][p.start : p.end]
        if digest(raw) != p.fingerprint:
            raise ValueError("changed paragraph")
        overlap = len(terms & grams(raw))
        if overlap >= 3:
            candidates.append(
                (
                    20000 * overlap // (len(terms) + len(grams(raw))),
                    p.fingerprint,
                    p.kind,
                    raw,
                )
            )
    if not candidates:
        return dict(role="no_span")
    score, stamp, role, raw = max(candidates)
    a, b = profile(q.text), profile(raw)
    return dict(
        role=role,
        score=score,
        span=stamp,
        alternatives=sorted({x[2] for x in candidates}),
        differences=sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k)),
    )


def barrier(spans):
    if not spans:
        raise ValueError("empty sources")
    roles = {s["role"] for s in spans}
    if "review" in roles:
        return "review"
    if "no_span" in roles:
        return "no_span"
    if roles - {"principle", "statute"}:
        return "non_principle"
    diff = {k for s in spans for k in s.get("differences", [])}
    if diff & {"actors", "exception", "condition"}:
        return "scope"
    if diff & {"negation", "effect"}:
        return "effect"
    return "other"


def audit(index, q, row, reference, previous, current):
    if q.key != row["query"] or any(
        x["claim"] != row["claim"] for x in (reference, previous, current)
    ):
        raise ValueError("unaligned claim")
    report = row["audit"]
    if not report or report["new"] or previous["state"] in {"TRUE", "FALSE"}:
        return
    keys = sources(reference)
    index.find(q)
    hits = index.candidates[q][1]
    if (
        not keys
        or digest(keys) != report["reference"]
        or digest(hits) != row["mixed"]
        or set(keys) - set(hits)
    ):
        raise ValueError("changed candidates")
    spans = [inspect_span(index, q, k) for k in keys]
    return dict(
        claim=row["claim"],
        spans=spans,
        barrier=barrier(spans),
        recovered=current["state"] in {"TRUE", "FALSE"},
    )
