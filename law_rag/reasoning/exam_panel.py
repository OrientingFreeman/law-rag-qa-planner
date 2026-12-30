"""Constrained fusion of soft opinions. Independent deductions and conflicts always win."""

from collections import Counter
from math import log, isfinite
from .exam_independent import truth
from .exam_decisions import constrain, enumerate_mass
from .exam_router import best
from .exam_juror import OUTCOMES
from .exam_live import probabilities

POLICY = dict(
    min_confidence=0.58,
    min_lead=0.22,
    min_search=0.22,
    direct=0.12,
    case_weight=0.82,
    discovery_weight=0.55,
    fragment=0.6,
    swap=0.32,
)


def signal(votes, kind=None):
    accepted = []
    seen = set()
    for vote in votes:
        h, r = vote["hit"], vote["view"]
        if (kind and h["kind"] != kind) or h["excerpt"] in seen:
            continue
        ps = r["p"]
        if (
            len(ps) != 4
            or not all(isfinite(v) and 0 <= v <= 1 for v in ps)
            or abs(sum(ps) - 1) > 1e-6
        ):
            raise ValueError("invalid jury probability")
        sign = ps[0] - ps[1]
        if r["outcome"] != OUTCOMES[ps.index(max(ps))] and ps.count(max(ps)) == 1:
            raise ValueError("incorrect outcome")
        if (
            r["outcome"] not in OUTCOMES[:2]
            or max(ps) < POLICY["min_confidence"]
            or abs(sign) < POLICY["min_lead"]
            or h["score"] < POLICY["min_search"]
        ):
            continue
        seen.add(h["excerpt"])
        weight = min(1.0, h["score"] * 1.6)
        if h["kind"] == "case":
            weight *= POLICY["case_weight"]
        if not h["complete"]:
            weight *= POLICY["fragment"]
        if h["tier"] == "discovery":
            weight *= POLICY["discovery_weight"]
        accepted.append(sign * weight)
    if not accepted:
        return 0.0, "none"
    if min(accepted) < 0 < max(accepted):
        return 0.0, "disagreement"
    return sum(accepted) / len(accepted), "used"


def scores(logits, temp):
    ps = probabilities([v / temp for v in logits])
    return [log(max(p, 1e-12)) for p in ps]


def combine(layout, record, jury, raw, direct, calibration, kind=None, use_direct=True):
    checks = record["checks"]
    limits = constrain(layout, checks, record["relative"])
    if limits != record["limits"] or len(jury) != len(checks):
        raise ValueError("panel alignment")
    initial = record["decision"]["choice"]
    for c, j in zip(checks, jury, strict=True):
        if c["claim"] != j["search"]["claim"]:
            raise ValueError("different proposition")
    if limits["conflict"]:
        return dict(choice=None, method="conflict")
    if limits["rule_choice"] is not None:
        return dict(choice=limits["rule_choice"], method="deduction")
    if not layout.patterns or record["relative"]:
        return dict(choice=initial, method="context")
    signals = []
    for c, j in zip(checks, jury, strict=True):
        signals.append((0.0, "known") if truth(c) is not None else signal(j["votes"], kind))
    summary = Counter(x[1] for x in signals)
    if not summary["used"]:
        return dict(choice=initial, method="unchanged", signals=summary)
    # Discount duplicate evidence when several options reuse the same source.
    reused = Counter(h["hit"]["id"] for j in jury for h in j["votes"])
    shift = [
        v / max([1] + [reused[h["hit"]["id"]] for h in j["votes"]])
        for (v, _), j in zip(signals, jury)
    ]
    prior = scores(raw[0]["logits"], 1.6)
    plain = scores(direct, 2.0)
    if layout.kind == "single":
        adjusted = [
            p
            + sum(
                delta if expected else -delta
                for expected, delta in zip(pattern, shift, strict=True)
            )
            for p, pattern in zip(prior, layout.patterns, strict=True)
        ]
    else:
        deltas = [v["logits"][0] - v["logits"][1] + s for v, s in zip(raw[1:], shift, strict=True)]
        _, mass = enumerate_mass(layout, checks, deltas, calibration)
        adjusted = [log(max(x, 1e-12)) + 0.24 * p for x, p in zip(mass, prior, strict=True)]
    if use_direct:
        adjusted = [x + POLICY["direct"] * max(-3, p) for x, p in zip(adjusted, plain, strict=True)]
    feasible = limits["feasible"]
    candidate = best([v if i in feasible else -1e10 for i, v in enumerate(adjusted, 1)])
    # Require a margin over the previous feasible answer. Do not break ties by position.
    take = (
        candidate is not None
        and candidate != initial
        and (
            initial not in feasible
            or adjusted[candidate - 1] - adjusted[initial - 1] >= POLICY["swap"]
        )
    )
    return dict(
        choice=candidate if take else initial,
        method="changed" if take else "retained",
        signals=summary,
        proposed=candidate,
        shift=[round(s, 7) for s in shift],
    )
