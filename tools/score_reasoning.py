"""Grade only complete, frozen results, separating regression from first-use transfer."""

import argparse
from pathlib import Path
from collections import Counter, defaultdict
from hashlib import sha256
from tools.run_reasoning import lock, read, CONTROL
from tools.prepare_reasoning import validate, extract, DATA, SPLIT, digest, save
from tools.reasoning_pairs import key_marks
from tools.score_hybrid import paired
from tools.live_results import totals
from law_rag.reasoning.exam_decisions import layout_for
from law_rag.reasoning.exam_independent import truth
from law_rag.reasoning.exam_failures import signals


def group_metrics(rows, records, keys, omit=()):
    old = [r["base"] for r in records]
    new = [r["choice"] for r in records]
    kinds = defaultdict(Counter)
    states = Counter()
    errors = {}
    methods = Counter()
    binary = Counter()
    seen = compared = matched = 0
    for i, (row, r, key) in enumerate(zip(rows, records, keys, strict=True), 1):
        if i in omit:
            continue
        layout = layout_for(row)
        if r["kind"] != layout.kind or tuple(c["label"] for c in r["checks"]) != layout.labels:
            raise ValueError("layout or checks changed")
        stats = kinds[r["kind"]]
        stats["questions"] += 1
        stats["base_correct"] += r["base"] == key
        stats["correct"] += r["choice"] == key
        methods[r["method"]] += 1
        if s := signals(r, key):
            errors[str(i)] = s
        # Inferred labels are not independently adjudicated. Never infer item truth
        # from relative superlatives, counts or ambiguous contexts.
        pattern = (
            layout.patterns[key - 1]
            if layout.patterns and layout.kind != "count" and "가장" not in row[0]
            else None
        )
        for j, c in enumerate(r["checks"]):
            states[c["state"]] += 1
            seen += c["source"] is not None
            v = truth(c)
            if pattern and "beliefs" in r and v is None:
                probability = r["beliefs"][j]
                binary["compared"] += 1
                binary["matched"] += probability != 0.5 and (probability > 0.5) == pattern[j]
                binary["abstained"] += probability == 0.5
            if v is not None and pattern:
                compared += 1
                matched += v == pattern[j]
    return dict(
        base=totals(old, keys, omit),
        routed=totals(new, keys, omit),
        changes=paired(old, new, keys, omit),
        kinds=kinds,
        methods=methods,
        states=states,
        attached=seen,
        errors=errors,
        combination_estimates=dict(binary),
        derived_truth=dict(compared=compared, matched=matched),
    )


def score(batch, result, frozen, path):
    day = validate(batch)
    if (
        lock(result) != frozen
        or frozen["batch"] != digest(batch)
        or frozen["day"] != day
        or frozen["questions"] != len(batch["rows"])
        or frozen["control"] != CONTROL
    ):
        raise ValueError("run identity mismatch")
    meta = read(SPLIT)
    year = str(batch["year"])
    raw = path.read_bytes()
    if (
        sha256(raw).hexdigest() != meta["controls"][year]
        or extract(raw, len(batch["rows"])) != batch["rows"]
    ):
        raise ValueError("different paper")
    keys = key_marks(raw, len(batch["rows"]))
    args = (batch["rows"], result["records"], keys)
    result = dict(
        year=year,
        role=meta["papers"][year]["role"],
        lock=digest(frozen),
        all=group_metrics(*args),
        distinct=group_metrics(*args, batch["overlaps"]),
    )
    main = result["all"]["routed"]
    result["target_80"] = main["correct"] * 5 >= main["questions"] * 4
    if year == "2020":
        ref = read(DATA / "exam_hybrid_lock.json")
        result["matches_104"] = frozen["predictions"]["base"] == ref["predictions"]["integrated"]
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("batch", "result", "lock", "page", "output"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    save(a.output, score(read(a.batch), read(a.result), read(a.lock), a.page))
