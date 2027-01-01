"""Inspect overlap in registered abstentions. Requires no key or model call."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from law_rag.reasoning.dep384_audit import blockers
from .run_role414 import DAYS, paper, projection_groups, digest, span
from .score_role414 import registered


def analyze(rows, run):
    year = run["year"]
    if digest(rows) != run["paper"]:
        raise ValueError("different paper")
    groups = list(projection_groups(rows, DAYS[year]))
    queries = ((n, k, q) for n, (_, g) in enumerate(groups) for _, k, q in g)
    gaps = defaultdict(set)
    role_states = Counter()
    markers = Counter()
    combinations = Counter()
    condition_groups = set()
    distance = Counter()
    pending_counts = Counter()
    resolved_in = set()
    sources = Counter()
    for (n, k, q), item, c in zip(
        queries, run["audit"], span.flatten(run["records"]["full"]), strict=True
    ):
        if (
            (n, k, q.key) != (item["group"], item["claim"], c["query"])
            or k != c["claim"]
            or item["pending"] != (c["state"] not in ("TRUE", "FALSE"))
        ):
            raise ValueError("changed diagnostic group")
        if not item["pending"]:
            if item["target"]:
                resolved_in.add(n)
            continue
        pending_counts[n] += 1
        gaps[n].add(item["prior"])
        role_states[item["state"]] += 1
        if item["prior"] == "unsupported":
            markers.update(blockers(q.text))
            combinations["+".join(item["markers"]) or "none"] += 1
            if "condition" in item["markers"]:
                condition_groups.add(n)
        if item["reading"] is not None:
            sources.update(item["screens"])
    distance.update(str(pending_counts[n]) for n in resolved_in)
    return dict(
        remaining_in_improved_questions=distance,
        unparsed_combinations=combinations,
        unparsed_condition_questions=len(condition_groups),
        questions=len(groups),
        pending=len(gaps),
        joint=Counter("+".join(sorted(v)) for v in gaps.values()),
        unsupported_markers=markers,
        role_candidates=sources,
        role_states=role_states,
    )


def report(pool, root, mode):
    return {
        str(r["year"]): analyze(paper(pool, root, r["year"]), r)
        for _, r in registered(root, mode)
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pool", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("mode", choices=("normal", "reverse"))
    print(json.dumps(report(**vars(p.parse_args())), indent=2, sort_keys=True))
