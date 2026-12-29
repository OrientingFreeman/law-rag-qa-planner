"""Lock full run artifacts without the answer key, then score only the locked cohort."""

import argparse
from collections import Counter
import json
from pathlib import Path

from tools.live_paper import LIVE
from tools.live_results import totals, digest, best
from tools.review_live import choose
from tools.score_autonomous import keys
from tools.solve_live import decisions
from tools.live_route import ROUTE, group
from law_rag.reasoning.exam_live import RUNTIME, SHA256, probabilities

LOCKED = LIVE.with_name("exam_live_lock.json")
METRICS = LIVE.with_name("exam_live_metrics.json")
METHODS = ("previous", "model", "hybrid", "routed", "revised", "grounded")
PRIMARY = "grounded"


def artifacts(folder):
    return {
        k: json.loads((folder / (k + ".json")).read_text())
        for k in ("inference", "features", "report")
    }


def seal(data, spec):
    run, f, r = (data[k] for k in ("inference", "features", "report"))
    n = spec["questions"]
    if any(x["batch"] != spec["batch"] for x in (run, f, r)) or f["date"] != spec["day"]:
        raise ValueError("different blind cohort")
    if (
        run["weights"] != SHA256
        or run["runtime"] != RUNTIME
        or r["model_run"] != digest(run)
        or r["features"] != digest(f)
        or r["router"] != digest(json.loads(ROUTE.read_text()))
        or r["previous"] != f["previous"]
    ):
        raise ValueError("artifact mismatch")
    if any(
        len(x) != n
        for x in [run["records"], f["records"], r["alignments"], *[r[m] for m in METHODS]]
    ):
        raise ValueError("truncated evaluation")
    for name in METHODS:
        if any(x is not None and (type(x) != int or not 1 <= x <= 4) for x in r[name]):
            raise ValueError("invalid prediction")
    if [best(row["logits"]) for row in run["records"]] != r["model"]:
        raise ValueError("model selection mismatch")
    reviewed = [x["question"] for x in r["reviews"]]
    if sorted(set(reviewed)) != reviewed or any(
        type(i) != int or not 1 <= i <= n for i in reviewed
    ):
        raise ValueError("invalid review positions")
    for i, (pre, post) in enumerate(zip(r["revised"], r[PRIMARY], strict=True), 1):
        if i not in reviewed and pre != post:
            raise ValueError("unreviewed overwrite")
    for audit in r["reviews"]:
        i = audit["question"] - 1
        record = f["records"][i]
        if (
            record["rule"]
            or record["conflict"]
            or any(record["matches"])
            or any(r["alignments"][i])
            or not audit["evidence"]
            or any(e["day"] > spec["day"] for e in audit["evidence"])
        ):
            raise ValueError("invalid review scope")
        if (
            choose(
                r["revised"][i],
                r["model"][i],
                r["previous"][i],
                record["eligible"],
                audit["result"]["logits"],
            )
            != r[PRIMARY][i]
        ):
            raise ValueError("review selection mismatch")
    for row in run["records"] + [x["result"] for x in r["reviews"]]:
        probabilities(row["logits"])
    return dict(
        spec=digest(spec),
        primary=PRIMARY,
        artifacts={k: digest(v) for k, v in data.items()},
        predictions={k: digest(r[k]) for k in METHODS},
        sources=dict(Counter(x["source"] for x in decisions(r, f))),
        reviews=len(reviewed),
    )


def diagnose(report, features, sheet):
    """Disjoint error buckets and paired transitions, never inputs to inference."""
    reviewed = {r["question"] for r in report["reviews"]}
    buckets = {}
    polarity = {}
    changes = Counter()
    for i, (pre, post, feat, votes, key) in enumerate(
        zip(
            report["revised"],
            report[PRIMARY],
            features["records"],
            report["alignments"],
            sheet,
            strict=True,
        ),
        1,
    ):
        if i in reviewed:
            cause = "reviewed"
            if pre != post:
                changes["fixed" if key == post else "lost" if key == pre else "still_wrong"] += 1
        elif feat["conflict"] or feat["rule"]:
            cause = "rule_or_conflict"
        elif feat["positive"] is None:
            cause = "complex_or_unknown_direction"
        elif any(feat["matches"]) or any(votes):
            cause = "aligned"
        else:
            cause = "no_second_pass"
        for table, name in ((buckets, cause), (polarity, group(feat))):
            entry = table.setdefault(name, dict(questions=0, correct=0))
            entry["questions"] += 1
            entry["correct"] += int(post == key)
    return dict(
        groups=buckets,
        polarity=polarity,
        changes={k: changes[k] for k in ("fixed", "lost", "still_wrong")},
    )


def evaluate(data, spec, keyfile):
    if seal(data, spec) != json.loads(LOCKED.read_text()):
        raise ValueError("prediction drift before scoring")
    sheet = keys(keyfile, spec["key"], "형사소송법", spec["grade"], spec["questions"])
    r = data["report"]
    result = {"primary": PRIMARY, "analysis": diagnose(r, data["features"], sheet)}
    for group, excluded in (("all", ()), ("without_overlaps", spec["overlaps"])):
        result[group] = {name: totals(r[name], sheet, excluded) for name in METHODS}
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--lock", action="store_true")
    g.add_argument("--key", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    data = artifacts(a.folder)
    spec = json.loads(LIVE.read_text())
    result = seal(data, spec) if a.lock else evaluate(data, spec, a.key)
    if a.check and result != json.loads((LOCKED if a.lock else METRICS).read_text()):
        raise ValueError("reference result changed")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
