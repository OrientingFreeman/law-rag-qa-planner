"""367. Diagnose source coverage after inference. Never assign truth from rank."""

from collections import Counter


def classify(*, resolved, scoped, paths, legacy, shortlist, parsed, nearby, blocked):
    """Attribute only demonstrable misses. Unknown coverage stays unknown.

    legacy is the previous broad candidate set, not a list of gold authorities.
    Source identities must include a statute's paragraph or a court document id.
    """
    if resolved:
        return "already_decided"
    if scoped:
        return "context_or_task"
    if paths:
        if not paths.intersection(shortlist):
            return "outside_shortlist"
        if paths.intersection(legacy):
            return "interpretation_recovered"
        return "retrieval_and_interpretation"
    if blocked:
        return "source_review"
    if not parsed:
        return "unsupported_construction"
    if nearby:
        return "incomplete_alignment"
    return "coverage_unknown"


def summarize(rows):
    cohort = [r for r in rows if r["primary_miss"]]
    if len({r["claim"] for r in rows}) != len(rows):
        raise ValueError("duplicate diagnosis")
    return dict(
        claims=len(rows),
        stops=Counter(r["cause"] for r in rows),
        primary_misses=Counter(r["cause"] for r in cohort),
        low_overlap=Counter(r["cause"] for r in cohort if r["low"]),
        sources=Counter(k for r in rows for k in r["lanes"]),
        controls=Counter(c["kind"] for r in rows for c in r["controls"]),
    )
