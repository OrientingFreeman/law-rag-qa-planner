"""Diagnosis before fallback, final accounting after all vetoes. No gold labels."""

from collections import Counter
import re

from .exam_entailment import UNKNOWN
from .exam_projections import project, render
from .exam_requirement_alignment import bind, compare_fields, usable

VERSION = "kr.criminal.coverage.29"
ACTIONS = {
    "context_review": "inspect_shared_context",
    "input_review": "check_boundaries",
    "date_review": "verify_effective_date",
    "no_evidence": "extend_sources",
    "conflict": "reconcile_evidence",
    "protected_hold": "inspect_prior_veto",
    "weak_overlap": "inspect_retrieval",
    "holding_review": "compare_case_facts",
    "source_review": "verify_version_or_status",
    "list_review": "bind_each_list_item",
    "reference_review": "resolve_reference",
    "exception_review": "compare_exception_scope",
    "compound_review": "align_each_clause",
    "role_review": "check_actor_binding",
    "condition_review": "compare_conditions",
    "predicate_review": "compare_predicate",
}


def grams(s):
    s = render(s)
    return {s[i : i + 3] for i in range(len(s) - 2)} or {s}


def diagnose(text, frame, bank, ranked):
    """Rank a review task, never use overlap to change a truth value."""
    alignment = frame["alignment"]
    previous = alignment["reason"]
    hold = frame.get("hold")
    out = dict(version=VERSION, alignment=previous, prior_hold=hold, review_required=True)
    stop = previous in {
        "context_review",
        "date_review",
        "input_review",
        "no_evidence",
        "protected_hold",
        "conflict",
        "alignment_conflict",
    }
    if stop:
        category = "conflict" if previous == "alignment_conflict" else previous
    elif hold and "conflict" in hold:
        category = "conflict"
    elif hold and hold != "no_rule":
        category = "compound_review" if hold == "compound_review" else "protected_hold"
    elif not ranked:
        category = "no_evidence"
    else:
        tokens = grams(text)
        matches = [(tokens & grams(u.text), u) for u in ranked]
        best, u = max(matches, key=lambda row: len(row[0]))
        overlap = len(best)
        changes = {
            k: v["change"] for k, v in compare_fields(u.text, text).items() if v["change"] != "same"
        }
        out.update(
            candidate=u.key,
            source_status=u.status,
            changes=changes,
            matched=overlap,
            total=len(tokens),
        )
        if previous == "partial":
            category = "compound_review"
        elif overlap * 100 < 45 * len(tokens):
            category = "weak_overlap"
            combined = len(set().union(*(terms for terms, _ in matches)))
            out.update(
                combined=combined,
                retrieval="distributed" if combined * 100 >= 45 * len(tokens) else "sparse",
            )
        elif u.case and u.status == "precedent_review":
            category = "holding_review"
        elif not usable(bank, u):
            category = "source_review"
        elif u.items:
            category = "list_review"
        elif re.search(r"전항|전조|이경우|제\d+(?:조|항)", render(u.text)):
            category = "reference_review"
        elif re.search("단,|예외|제외|불구하고|한하여", render(u.text) + render(text)):
            category = "exception_review"
        elif re.search("있고,|있으며,|없고,|하지만|못하고,|[.。]", render(text)):
            category = "compound_review"
        elif "actor" in changes:
            category = "role_review"
        elif "condition" in changes:
            category = "condition_review"
        else:
            category = "predicate_review"
    out.update(category=category, next_check=ACTIONS[category])
    if out.get("retrieval") == "distributed":
        out["next_check"] = "inspect_joint_sources"
    return out


def review(bank, text, frame, hits, expand):
    if hits:
        return hits
    prior = frame["alignment"]
    attempt = prior["reason"] in {"unresolved", "partial"} and frame.get("hold") in {
        "no_rule",
        "compound_review",
    }
    ranked = [u for u, _ in bank.rank(text, 8)] if attempt else []
    audit = frame["diagnosis"] = diagnose(text, frame, bank, ranked)
    if not expand or not attempt:
        return hits
    relation, steps = project(bank, text, ranked)
    if relation == UNKNOWN:
        return hits
    result = dict(prior, version=VERSION, relation=relation, steps=steps, reason="verified")
    if relation == "conflict":
        result.update(reason="conflict", relation=UNKNOWN)
    if steps and steps[0]["basis"] == "shared_topic":
        result["operator"] = "all"
    audit["rules"] = [s["basis"] for s in steps]
    if frame["hold"] == "compound_review":
        # Only proofs consuming both the operative clause and its qualification
        # may discharge the old compound guard. Never open a pre-existing veto.
        allowed = {
            "shared_condition",
            "decision_reference",
            "with_exception",
            "exception_chain",
            "consequence",
            "shared_topic",
        }
        if any(s["basis"] not in allowed for s in steps) or frame.get("comparisons"):
            return hits
        frame["hold"] = "no_rule"
        hits = bind(frame, hits, result)
        if not hits and frame["hold"] == "no_rule":
            frame["hold"] = "compound_review"
        return hits
    return bind(frame, hits, result)


def finish(frame, truth):
    audit = frame.get("diagnosis")
    if audit is None and truth is None:
        audit = frame["diagnosis"] = dict(
            version=VERSION,
            category="protected_hold",
            review_required=True,
            next_check=ACTIONS["protected_hold"],
        )
    if audit is not None:
        audit.update(
            outcome="resolved" if truth is not None else "held", final_hold=frame.get("hold")
        )
    return audit


class Diagnostics:
    def __init__(self):
        self.counts = Counter()
        self.remaining = Counter()
        self.rules = Counter()
        self.queue = Counter()

    def add(self, audit, trace=None):
        if not audit:
            return
        key = audit["category"]
        self.counts[key] += 1
        if audit["outcome"] == "held":
            self.remaining[key] += 1
            self.queue[audit["next_check"]] += 1
        else:
            self.rules.update(sorted(set(audit["rules"])))
        if trace is not None:
            trace["diagnosis"] = audit

    def report(self):
        return dict(
            version=VERSION,
            diagnosed=sum(self.counts.values()),
            resolved=sum(self.counts.values()) - sum(self.remaining.values()),
            initial=dict(self.counts),
            remaining=dict(self.remaining),
            next_checks=dict(self.queue),
            rules=dict(self.rules),
        )
