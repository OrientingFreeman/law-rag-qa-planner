"""Build reproducible traces of the six checks, with numeric model opinions kept soft."""

from .exam_elements import elements
from .exam_modality import predicate
from .exam_judge_trials import chat, digest, pick
from .exam_trial_metrics import calibrated
from .exam_juror import OUTCOMES, reading
from .exam_refutation import assess


def eligible(hit):
    return (
        hit["complete"]
        and not hit["mismatch"]
        and hit["tier"] not in ("discovery", "duplicate")
        and hit["score"] >= 0.27
    )


def select(j):
    candidates = [v["hit"] for v in j["votes"] if eligible(v["hit"])]
    return max(candidates, key=lambda h: h["score"], default=None)


def review(claim, source, hit, day):
    if digest(source) != hit["excerpt"] or not day:
        raise ValueError("unbound source")
    c, s = elements(claim), elements(source)
    delta = s.differences(c)
    verdict = assess(source, claim)
    return dict(
        assertion=digest(claim),
        slots=c.fingerprint(),
        authority=dict(unit=hit["id"], asof=day, excerpt=hit["excerpt"], kind=hit["kind"]),
        requirements={
            k: v for k, v in delta.items() if k not in ("operative", "mode", "exceptions")
        },
        exceptions=dict(change=delta.get("exceptions", "same"), contrary=hit["contrary"]),
        effect=dict(
            source=predicate(source).mode,
            claim=predicate(claim).mode,
            change=delta.get("operative", "same"),
        ),
        comparison=dict(result=verdict.value, method=verdict.basis, trace=verdict.binding),
    )


def measure(raw, text, fit):
    base = reading(raw, text)
    p = calibrated(raw["logits"], fit["temperature"])
    i = pick(p)
    return dict(
        base, p=[round(x, 8) for x in p], outcome=OUTCOMES[i] if i is not None else "insufficient"
    )


def request(claim, source, fit):
    return chat(source, claim, fit["mode"])
