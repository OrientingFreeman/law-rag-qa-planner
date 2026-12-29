"""Compare two predictors per question polarity on previously scored exams."""

from tools.live_results import predict, totals, digest
from tools.calibrate_live import POLICY, json, SPEC, keys

ROUTE = POLICY.with_name("exam_live_route.json")


def group(record):
    return {True: "positive", False: "negative", None: "complex"}[record["positive"]]


def fit(result, features, sheet):
    samples = {k: [] for k in ("positive", "negative", "complex")}
    for old, new, r, key in zip(
        result["previous"], result["hybrid"], features["records"], sheet, strict=True
    ):
        if old and not r["rule"] and not r["conflict"]:
            samples[group(r)].append((int(old == key), int(new == key)))
    summary = {}
    for k, items in samples.items():
        old = sum(x for x, _ in items)
        new = sum(x for _, x in items)
        summary[k] = dict(
            paired=len(items),
            previous=old,
            hybrid=new,
            use_previous=len(items) >= 8 and old >= new + 2,
        )
    return summary


def route(result, features, summary):
    if result["features"] != digest(features):
        raise ValueError("different feature artifact")
    answers = []
    for old, new, r in zip(result["previous"], result["hybrid"], features["records"], strict=True):
        preferred = summary[group(r)]["use_previous"]
        if preferred and old and not r["conflict"] and not r["rule"] and r["eligible"][old - 1]:
            answers.append(old)
        else:
            answers.append(new)
    return dict(result, routed=answers)


def calibration(batch, run, features, path):
    policy = json.loads(POLICY.read_text())
    if [digest(x) for x in (batch, run, features)] != [
        policy[k] for k in ("batch", "run", "features")
    ]:
        raise ValueError("calibration artifacts changed")
    result = predict(batch, run, features, **policy["policy"])
    sheet = keys(path, json.loads(SPEC.read_text())["key"], "형사소송법", "7급", 25)
    summary = fit(result, features, sheet)
    predictions = route(result, features, summary)["routed"]
    return dict(policy=digest(policy), groups=summary, development=totals(predictions, sheet))
