"""Pair a replay-checked hybrid run with the frozen stage 97 run on the same exam."""

import argparse
from collections import Counter
import json
from pathlib import Path

from tools.score_grade7 import score, sheet
from tools.verify_exam import digest, lock, save

DATA = Path(__file__).resolve().parents[1] / "evaluation" / "datasets"


def paired(before, after, keys, omit=()):
    changes = {"fixed": [], "lost": [], "changed_wrong": []}
    for i, (a, b, answer) in enumerate(zip(before, after, keys, strict=True), 1):
        if i in omit or a == b:
            continue
        category = "fixed" if b == answer else "lost" if a == answer else "changed_wrong"
        changes[category].append(i)
    return changes


def check_audit(report, run):
    if any(report[k] != run[k] for k in ("batch", "date")):
        raise ValueError("different audit inputs")
    status = Counter()
    for d, r in zip(report["records"], run["records"], strict=True):
        if d["hits"] != r["evidence"] or d["kind"] != r["review"]["kind"]:
            raise ValueError("different evidence")
        if not d["base_tokens"] <= d["used_tokens"] <= min(3040, d["base_tokens"] + 850):
            raise ValueError("invalid prompt budget")
        if d["hits"] and d["used_tokens"] != r["inference"]["tokens"]:
            raise ValueError("inconsistent token count")
        ids = {h["id"] for h in d["hits"]}
        assigned = set()
        for o, c in zip(d["options"], r["review"]["checks"], strict=True):
            eligible = [p["id"] for p in o["ranked"] if p["accepted"]]
            k = o["candidate"]
            if k is not None:
                if k not in eligible[:3]:
                    raise ValueError("unranked source")
                assigned.add(k)
            expected = "hit" if k is not None else "budget" if eligible else "miss"
            if o["label"] != c["label"] or o["status"] != expected:
                raise ValueError("inconsistent option")
            status[expected] += 1
        if assigned != ids:
            raise ValueError("unaccounted evidence")
    if status != report["option_status"] or report["retrieved"] != sum(
        bool(r["evidence"]) for r in run["records"]
    ):
        raise ValueError("inconsistent coverage")
    return dict(status)


def retrieval_changes(baseline, original, report):
    if any(original[k] != report[k] for k in ("batch", "date")):
        raise ValueError("different original audit")
    counts = Counter()
    recovered = []
    kept = top = 0
    for i, (old, new, r) in enumerate(
        zip(original["records"], report["records"], baseline["records"], strict=True), 1
    ):
        if old["hits"] != r["evidence"]:
            raise ValueError("baseline evidence mismatch")
        for a, b in zip(old["options"], new["options"], strict=True):
            if a["label"] != b["label"]:
                raise ValueError("different proposition labels")
            counts[a["status"] + "_to_" + b["status"]] += 1
            if b["status"] == "hit":
                top += b["ranked"][0]["id"] == b["candidate"]
                kept += a["status"] == "hit" and a["candidate"] == b["candidate"]
                if a["status"] == "budget":
                    recovered.append([i, b["label"]])
    return dict(
        transitions=dict(counts),
        same_source=kept,
        first_rank=top,
        recovered_budget=recovered,
        previous_misses=original["miss_reasons"],
        inserted=sum(len(r["hits"]) for r in report["records"]),
    )


def compare(batch, baseline, current, expected, original, audit, source):
    old = json.loads((DATA / "exam_grade7_lock.json").read_text())
    if lock(baseline) != old or lock(current) != expected:
        raise ValueError("changed predictions")
    for key in (
        "batch",
        "date",
        "direct_run",
        "weights",
        "threads",
        "runtime",
        "checked",
        "layouts",
    ):
        if old[key] != expected[key]:
            raise ValueError("different controls")
    if old["predictions"]["direct"] != expected["predictions"]["direct"]:
        raise ValueError("changed direct choices")
    status = check_audit(audit, current)
    changes = retrieval_changes(baseline, original, audit)
    result = score(batch, current, expected, source)
    keys = sheet(source.read_bytes())
    before, after = ([r["integrated"] for r in run["records"]] for run in (baseline, current))
    return dict(
        baseline=old["run"],
        audit=digest(audit),
        original_audit=digest(original),
        retrieval_changes=changes,
        coverage=status,
        retrieval=audit["summary"],
        evaluation=result,
        changes=paired(before, after, keys),
        distinct_changes=paired(before, after, keys, batch["overlaps"]),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    inputs = ("batch", "baseline", "current", "lock", "original", "audit")
    for k in (*inputs, "source", "output"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    data = [json.loads(getattr(a, k).read_text()) for k in inputs]
    save(a.output, compare(*data, a.source))
