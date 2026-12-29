"""Verify every prediction artifact before opening any answer sheet. Emit only totals."""

import argparse
import json
from pathlib import Path
import re

from tools.exam_independent import SPEC, MANIFEST, digest
from tools.transfer_exam import layout
from tools.check_exam_coverage import KEYS, BASELINE

LOCK = SPEC.with_name("exam_auto_lock.json")
RESULT = SPEC.with_name("exam_auto_metrics.json")


def keys(path, checksum, subject, form, n):
    text = layout(path, checksum)
    found = [
        line.split()[3:]
        for line in text.splitlines()
        if re.match(rf"^\s*\d+\s+{subject}\s+{form}\s+", line)
    ]
    if len(found) != 1 or len(found[0]) != n or set(found[0]) - set("1234"):
        raise ValueError("unexpected key layout, grade or answer")
    return list(map(int, found[0]))


def totals(records, estimates, answers, exclude=()):
    answered = correct = ranked = hits = n = slots = decided = 0
    unsupported = partial = complete = 0
    for i, (r, e, key) in enumerate(zip(records, estimates, answers, strict=True), 1):
        if i in exclude:
            continue
        n += 1
        slots += len(r["truths"])
        count = sum(t is not None for t in r["truths"])
        if not r["truths"] or any(t is not None and type(t) is not bool for t in r["truths"]):
            raise ValueError("invalid truth vector")
        unsupported += count == 0
        partial += 0 < count < len(r["truths"])
        complete += count == len(r["truths"])
        decided += count
        choice = r["choice"]
        if choice is not None:
            if r["conflict"] or type(choice) is not int or not 1 <= choice <= 4:
                raise ValueError("invalid rule answer")
            answered += 1
            correct += choice == key
        if e is not None:
            if choice is not None or r["conflict"]:
                raise ValueError("ranker overwrite")
            if type(e["candidate"]) is not int or not 1 <= e["candidate"] <= 4:
                raise ValueError("invalid estimate")
            ranked += 1
            hits += e["candidate"] == key
    if not n:
        raise ValueError("empty cohort")
    return dict(
        questions=n,
        unit_coverage=dict(no_decision=unsupported, partial=partial, complete=complete),
        slots=slots,
        decided=decided,
        answered=answered,
        correct=correct,
        estimates=ranked,
        additional_correct=hits,
        passed=100 * correct >= 95 * n,
        passed_with_estimates=100 * (hits + correct) >= 95 * n,
    )


def inputs(folder):
    return {
        name: json.loads((folder / (name + ".json")).read_text())
        for name in ("test", "replay", "dev")
    }


def locks(runs):
    return {k: digest(r) for k, r in runs.items()}


def evaluate(folder, papers, regression_key, independent_key):
    runs = inputs(folder)
    if locks(runs) != json.loads(LOCK.read_text()):
        raise ValueError("prediction drift")
    result = {}
    for name, meta, path in (("test", SPEC, independent_key), ("replay", MANIFEST, regression_key)):
        spec = json.loads(meta.read_text())
        r = runs[name]
        if (
            r["batch"] != spec["batch"]
            or len(r["records"]) != spec["questions"]
            or sum(len(p["truths"]) for p in r["records"]) != spec["statements"]
        ):
            raise ValueError("changed test cohort")
        sheet = keys(path, spec["key"], "형사소송법", "7급", spec["questions"])
        result[name] = dict(
            training=r["training"],
            all=totals(r["records"], r["estimates"], sheet),
            distinct=totals(r["records"], r["estimates"], sheet, spec["overlaps"]),
        )
    sources = dict(KEYS)
    sources["2023-intro"] = (
        "2023-key.pdf",
        "나",
        "6879bf708fab024d590544bfef45f2c4f4a68db03802af2b42151d7535d6ce59",
    )
    sources["2026-military"] = (
        "military-key.pdf",
        "9급",
        json.loads(BASELINE.read_text())["key_digest"],
    )
    items = []
    answers = []
    for name, run in runs["dev"].items():
        file, grade, pin = sources[name]
        is_military = grade == "9급"
        sheet = keys(
            papers / file,
            pin,
            "형사소송법" if is_military else "형사소송법개론",
            grade,
            25 if is_military else 20,
        )
        items.extend(run["records"])
        answers.extend(sheet[i - 1] for i in run["ids"])
    if len(items) != 46 or len(answers) != 46:
        raise ValueError("development size")
    result["development"] = totals(items, [None] * 46, answers)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("folder", "papers", "regression_key", "independent_key"):
        p.add_argument(key, type=Path)
    p.add_argument("--check", action="store_true")
    args = vars(p.parse_args())
    check = args.pop("check")
    report = evaluate(**args)
    if check and report != json.loads(RESULT.read_text()):
        raise ValueError("metric drift")
    print(json.dumps(report, indent=2))
