"""Check model artifacts against every input and score full or distinct cohorts."""

from math import isfinite
from law_rag.reasoning.exam_live import digest, probabilities, SHA256, RUNTIME
from tools.live_exam import inputs


def best(scores):
    winners = [i + 1 for i, v in enumerate(scores) if v == max(scores)]
    return winners[0] if len(winners) == 1 else None


def validate(batch, run):
    texts = inputs(batch)
    if run["weights"] != SHA256 or run["runtime"] != RUNTIME or run["batch"] != digest(batch):
        raise ValueError("run identity mismatch")
    result = []
    for record, text in zip(run["records"], texts, strict=True):
        if (
            record["prompt"] != digest(text)
            or type(record["tokens"]) != int
            or not 0 < record["tokens"] < 3072
        ):
            raise ValueError("prompt mismatch")
        logits = record["logits"]
        if any(type(x) not in (float, int) or not isfinite(x) for x in logits):
            raise ValueError("invalid logits")
        probabilities(logits)
        result.append(logits)
    return result


def totals(predictions, keys, excluded=()):
    n = hits = answered = 0
    if len(set(excluded)) != len(excluded) or any(
        type(i) != int or not 1 <= i <= len(keys) for i in excluded
    ):
        raise ValueError("invalid overlap indices")
    for i, (candidate, key) in enumerate(zip(predictions, keys, strict=True), 1):
        for v in ([key] if candidate is None else [key, candidate]):
            if type(v) != int or not 1 <= v <= 4:
                raise ValueError("invalid option")
        if i in excluded:
            continue
        n += 1
        hits += candidate == key
        answered += candidate is not None
    if not n:
        raise ValueError("empty cohort")
    return dict(
        questions=n,
        answered=answered,
        correct=hits,
        percent=round(100 * hits / n, 2),
        passed=10 * hits > 7 * n,
    )


def combine(logits, record, history, contrast):
    """Adjust a model estimate. Keep confirmed rule results and conflicts separate."""
    if record["conflict"]:
        return None
    if record["rule"] is not None:
        return record["rule"]
    scores = []
    for logit, prior, match, eligible in zip(
        logits, record["history"], record["matches"], record["eligible"], strict=True
    ):
        weight = (1 if record["positive"] else -1) * match["score"] if match else 0
        scores.append(
            logit + history * max(-2, min(prior, 2)) + contrast * weight
            if eligible
            else float("-inf")
        )
    return best(scores)


def predict(batch, run, features, history, contrast):
    if features["batch"] != digest(batch):
        raise ValueError("feature mismatch")
    logits = validate(batch, run)
    choices = [
        combine(s, r, history, contrast) for s, r in zip(logits, features["records"], strict=True)
    ]
    return dict(
        batch=digest(batch),
        model_run=digest(run),
        features=digest(features),
        history=history,
        contrast=contrast,
        previous=features["previous"],
        model=[best(s) for s in logits],
        hybrid=choices,
    )
