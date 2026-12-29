"""Frozen routing policy. No scoring key, question number or year-dependent preference."""

from math import isfinite
from .exam_chains import Chains
from .exam_independent import CounterIndex
from .exam_decisions import (
    layout_for,
    constrain,
    enumerate_mass,
    category,
    shared_case,
    binary_subject,
)
from .exam_timeline import timeline
from .exam_live import probabilities
from .exam_verification import assess, decide

COMPOSITE = {"matrix", "group", "count"}


def best(scores):
    if len(scores) != 4 or not all(isfinite(x) for x in scores):
        raise ValueError("expected four finite choice scores")
    picks = [i for i, x in enumerate(scores, 1) if x == max(scores)]
    return picks[0] if len(picks) == 1 else None


def route(layout, checks, logits, deltas, calibration, relative=False):
    base = best(logits)
    limits = constrain(layout, checks, relative)
    result = dict(limits=limits, choice=None, ruled_out_model=base not in limits["feasible"])
    if limits["conflict"]:
        return dict(result, method="conflict")
    if limits["rule_choice"]:
        return dict(result, method="deduction", choice=limits["rule_choice"])
    if layout.kind in COMPOSITE:
        ps, mass = enumerate_mass(layout, checks, deltas, calibration)
        # The joint reading provides a weak prior. Zero-mass options stay excluded.
        prior = probabilities(logits)
        scores = [m * max(p, 1e-12) ** 0.15 for m, p in zip(mass, prior, strict=True)]
        return dict(result, method="combination", choice=best(scores), beliefs=ps, mass=mass)
    if layout.kind == "single" and not relative:
        pool = limits["feasible"]
        if len(pool) > 1 and base not in pool:
            # A single positive proof does not independently license a unique answer.
            largest = max(logits[i - 1] for i in pool)
            selected = [i for i in pool if logits[i - 1] == largest]
            return dict(
                result, method="elimination", choice=selected[0] if len(selected) == 1 else None
            )
        if len(pool) == 1 and base not in pool:
            return dict(result, method="review")
    return dict(result, choice=base, method="grounded" if layout.kind == "single" else "context")


class Router:
    def __init__(self, engine, calibration):
        self.chain = Chains(CounterIndex(engine))
        self.calibration = calibration

    def analyse(self, row, record, logits, deltas):
        layout = layout_for(row)
        stem = row[0].partition("?")[0]
        context = shared_case(row[0])
        if context:
            stem = context + " " + stem
        hits = record["hits"]
        checks = []
        for name, body, option in zip(layout.labels, layout.claims, record["options"], strict=True):
            if name != option["label"]:
                raise ValueError("misaligned claim")
            if category(row[0]):
                body = binary_subject(row[0], body)
            checks.append(self.chain.check(stem, body, option, hits))
        result = route(layout, checks, logits, deltas, self.calibration, "가장" in stem)
        old = assess(row, self.chain.engine, hits)
        result.update(
            kind=layout.kind,
            checks=checks,
            timeline=timeline(stem),
            claim_timelines=[timeline(x) for x in layout.claims],
            baseline_model=best(logits),
            base=decide(old, best(logits)),
        )
        return result
