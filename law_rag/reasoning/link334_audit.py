"""329. Post-inference accounting. Prior traces are never search inputs."""

from collections import Counter
import re
from .exam_live import digest

COURT = re.compile(r"^(p\d+)(?=$|[.:#@])")
LAW = re.compile(r"^(cpa|r|rules|jury)\.(\d+(?:-\d+)?\.\d+)(?=$|[:#@.])")


def sources(check):
    # A docket hit says nothing about whether the right sentence was found.
    keys = set()
    for path in check["proofs"]:
        for key in path["ids"]:
            if m := COURT.match(key):
                keys.add(m[1])
            elif m := LAW.match(key):
                family = "rules" if m[1] == "r" else m[1]
                keys.add(family + "." + m[2])
    return sorted(keys)


def cohort(row):
    return bool(row["unresolved"] and row["detail"] and row["reach"] == "whole_miss")


def diagnose(row, check, catalog, hits):
    if row["claim"] != check["claim"]:
        raise ValueError("misaligned reference")
    if not cohort(row):
        return None
    targets = sources(check)
    available = set(targets) & catalog
    ranks = [i for i, k in enumerate(hits, 1) if k in available]
    if not targets:
        state = "no_comparator"
    elif not available:
        state = "outside_catalog"
    elif not ranks:
        state = "retrieval_miss"
    elif not set(targets) <= set(hits):
        state = "partial"
    else:
        state = "all_retrieved"
    return dict(
        state=state,
        targets=len(targets),
        available=len(available),
        first=min(ranks, default=0),
        found=len(ranks),
        reference=digest(targets),
    )


def summarize(rows):
    states = Counter()
    recall = Counter()
    for item in rows:
        audit = item["audit"]
        if audit is None:
            continue
        states[audit["state"]] += 1
        for k in (1, 5, 12):
            recall[str(k)] += int(0 < audit["first"] <= k)
    return dict(states=states, hit_at=recall)
