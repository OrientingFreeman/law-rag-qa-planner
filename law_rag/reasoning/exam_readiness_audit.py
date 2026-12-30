"""Post-lock diagnostics. Signals on a correct answer do not establish guessing."""

from collections import Counter
from .exam_diagnostics import implied_labels, diagnose
from .exam_decisions import layout_for
from .exam_independent import truth
from .exam_panel import signal


def trace(record, jury, key, labels):
    arms = record["arms"]
    correct = arms["integrated"] == key
    flags = set(diagnose(record, labels, key))
    if correct and arms["rules"] is None:
        flags.add("correct_without_decisive_proof")
        if not record["limits"]["known"]:
            flags.add("correct_without_any_proof")
    if record["chronology"]["ambiguous"]:
        flags.add("ambiguous_timeline")
    for a, b, prefix in (("direct", "rag", "retrieval"), ("stage148", "integrated", "panel")):
        if (arms[a] == key) != (arms[b] == key):
            flags.add(prefix + ("_helped" if arms[b] == key else "_hurt"))
    for c, j, expected in zip(record["checks"], jury, labels, strict=True):
        if c["withheld"]:
            flags.add("withheld_evidence")
        if truth(c) is not None:
            if expected is not None and truth(c) != expected:
                flags.add("implied_proof_mismatch")
            continue
        if not j["search"]["ranking"]:
            flags.add("no_ranked_source")
        if any(v["hit"]["mismatch"] for v in j["votes"]):
            flags.add("scope_difference")
        if any(v["hit"]["tier"] == "discovery" for v in j["votes"]):
            flags.add("unverified_candidate")
        strength, why = signal(j["votes"])
        if why == "disagreement":
            flags.add("opposing_votes")
        if why == "used" and expected is not None and (strength > 0) != expected:
            flags.add("soft_vote_mismatch")
        for v in j["votes"]:
            if v["view"]["outcome"] in ("conditional", "insufficient"):
                flags.add(v["view"]["outcome"])
    return sorted(flags)


def audit(rows, records, juries, keys, omit=()):
    detail = {}
    counts = Counter()
    views = Counter()
    agreements = Counter()
    for i, (row, r, jury, key) in enumerate(zip(rows, records, juries, keys, strict=True), 1):
        if i in omit:
            continue
        labels = implied_labels(row, layout_for(row), key)
        flags = trace(r, jury, key, labels)
        correct = key == r["arms"]["integrated"]
        counts.update(flags)
        if not correct or flags:
            detail[str(i)] = dict(correct=correct, method=r["panel"]["method"], flags=flags)
        for j, expected in zip(jury, labels, strict=True):
            for v in j["votes"]:
                h = v["hit"]
                outcome = v["view"]["outcome"]
                views[outcome] += 1
                views[h["kind"]] += 1
                views["incomplete"] += int(not h["complete"])
            value, why = signal(j["votes"])
            if j["votes"]:
                agreements["read"] += 1
                agreements[why] += 1
            if expected is not None and why == "used":
                agreements["comparable"] += 1
                agreements["agreed"] += int((value > 0) == expected)
    return dict(flags=counts, detail=detail, readings=views, signals=agreements)


def readiness(metrics, stress):
    """Development thresholds are diagnostic. Passing cannot authorize another dataset."""

    def variant_rate(names, field):
        rows = [stress["variants"][name] for name in names]
        return sum(r[field] for r in rows), sum(
            r[f] for r in rows for f in ("retained", "reversed", "abstained")
        )

    def test(pair, required):
        n, d = pair
        return dict(
            numerator=n,
            denominator=d,
            minimum_percent=required,
            met=d > 0 and n * 100 >= d * required,
        )

    total = metrics["scores"]["integrated"]
    checks = dict(
        development=test((total["correct"], total["questions"]), 90),
        proof_coverage=test((metrics["confirmed"], metrics["claims"]), 60),
        rule_answers=test((metrics["scores"]["rules"]["answered"], total["questions"]), 50),
        wording=test(variant_rate(("particle", "paraphrase"), "retained"), 98),
        negation=test(variant_rate(("negation",), "reversed"), 90),
        independent=test((stress["independently_labelled"], 300), 100),
    )
    return dict(checks=checks, met=all(r["met"] for r in checks.values()))
