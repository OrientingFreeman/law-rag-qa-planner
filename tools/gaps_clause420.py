"""Inspect overlap in registered abstentions. Requires no key or model call."""

import argparse
from collections import Counter, defaultdict
import json
import re
from dataclasses import asdict
from law_rag.reasoning.clause420_scope import analyze as partition, features
from law_rag.reasoning.clause420_split import GUARDS
from law_rag.reasoning.clause420_guard import UNSAFE, outcome, read
from pathlib import Path

from law_rag.reasoning.dep384_audit import blockers
from .run_clause420 import DAYS, paper, projection_groups, digest, span
from .score_clause420 import registered


def bottleneck(text, parts):
    """First failed eligibility check, not a counterfactual gain estimate."""
    from law_rag.reasoning.match366_frame import surface

    if not parts:
        return "boundary"
    if not any(p.clause.relation in GUARDS for p in parts):
        return "no_outer_condition"
    if read(text):
        return "parsed"
    s = surface(text)
    if UNSAFE.search(s) or len(s) > 550:
        return "protected_or_complex"
    if parts[0].clause.relation not in GUARDS:
        return "linked_before_guard"
    if any(p.clause.relation not in GUARDS for p in parts[1:-1]):
        return "linked_after_guard"
    if not outcome((), parts[-1].clause.body):
        return "untyped_result"
    return "guard_restriction"


def analyze(rows, run):
    year = run["year"]
    if digest(rows) != run["paper"]:
        raise ValueError("different paper")
    groups = list(projection_groups(rows, DAYS[year]))
    queries = ((n, k, q) for n, (_, g) in enumerate(groups) for _, k, q in g)
    gaps = defaultdict(set)
    failures = Counter()
    signals = Counter()
    complex_markers = Counter()
    complex_groups = defaultdict(set)
    groups_by_feature = defaultdict(set)
    clause_states = Counter()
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
        parts = partition(q.text)
        if item["partition"] != digest([asdict(x) for x in parts]) or list(
            features(parts)
        ) != list(item["features"]):
            raise ValueError("unbound clause diagnostics")
        if item["focus"] and item["target"]:
            reason = bottleneck(q.text, parts)
            failures[reason] += 1
            if reason == "protected_or_complex":
                for name, pattern in (
                    ("participants", r"[甲乙丙丁]"),
                    ("latin_labels", r"[A-Z]"),
                    ("citation", r"「|제\s*\d+\s*조"),
                    ("parentheses", r"[(]"),
                ):
                    if re.search(pattern, q.text):
                        complex_markers[name] += 1
                        complex_groups[name].add(n)
            signals.update(item["features"])
            for feature in item["features"]:
                groups_by_feature[feature].add(n)
        pending_counts[n] += 1
        gaps[n].add(item["baseline"])
        clause_states[item["state"]] += 1
        if item["baseline"] == "unsupported":
            markers.update(blockers(q.text))
            combinations["+".join(item["markers"]) or "none"] += 1
            if "outer_condition" in item["features"]:
                condition_groups.add(n)
        if item["reading"] is not None:
            sources.update(item["screens"])
    distance.update(str(pending_counts[n]) for n in resolved_in)
    return dict(
        remaining_in_improved_questions=distance,
        pending_focus=failures,
        complex_markers=complex_markers,
        complex_questions={k: len(v) for k, v in complex_groups.items()},
        pending_signals=signals,
        affected_focus={k: len(v) for k, v in groups_by_feature.items()},
        unparsed_combinations=combinations,
        unparsed_outer_condition_questions=len(condition_groups),
        questions=len(groups),
        pending=len(gaps),
        joint=Counter("+".join(sorted(v)) for v in gaps.values()),
        unsupported_markers=markers,
        clause_candidates=sources,
        clause_states=clause_states,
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
