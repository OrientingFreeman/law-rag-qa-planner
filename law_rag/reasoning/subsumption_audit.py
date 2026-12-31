"""Stage 233. The first observable obstacle in a *previously frozen* abstention."""

from .exam_live import digest
from .passage_query import grams, readings


def diagnose(text, previous, search, docs):
    status = previous["status"]
    if status == "held":
        if search:
            raise ValueError("held claim entered retrieval")
        return dict(first="held")
    if search["query"]["identity"] != digest(text) or previous["identity"] != digest(text):
        raise ValueError("changed claim")
    if status in {"blocked", "veto"}:
        return dict(first=status, reason=previous.get("blocked", []))
    if status != "unmatched":
        raise ValueError("not an abstention")
    ranks = search["ranks"]["hybrid"]
    linked = {k for k, _ in previous["candidates"]}
    if not linked <= set(ranks):
        raise ValueError("candidate outside frozen ranking")
    words = grams(readings(text), 4)

    # Lexical overlap is a diagnostic proxy only. It never authorizes a vote.
    def overlap(k):
        d = docs[k]
        return len(words & (grams(readings(d["issue"]), 4) | grams(readings(d["summary"]), 4)))

    scores = {k: overlap(k) for k in ranks}
    strong = {k for k, v in scores.items() if v >= max(3, len(words) * 0.25)}
    if not strong:
        first = "weak_head_match"
    elif not strong & linked:
        first = "no_aligned_reasons"
    else:
        first = "unverified_elements"
    return dict(
        first=first,
        shared=max(scores.values(), default=0),
        terms=len(words),
        linked=len(linked),
        aligned=len(linked & strong),
    )
