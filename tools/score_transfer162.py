"""Verify both signed-off development manifests before opening either grading source."""

from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse
from .run_transfer162 import (
    ARMS,
    VERSION,
    CONTROL,
    prior,
    code,
    freeze,
    read,
    save,
    digest,
    DATA,
    validate_batch,
)
from .score_contribution import (
    pct,
    totals,
    paired,
    key_marks,
    extract,
    SPLIT,
    metrics,
    audit_labels,
    REVIEW_PIN,
)
from law_rag.reasoning.exam_decisions import layout_for, constrain
from law_rag.reasoning.exam_diagnostics import implied_labels
from law_rag.reasoning.exam_panel import signal
from law_rag.reasoning.exam_trial_metrics import summary


def verify(b, day, control, report, lock, judged, stress, trials):
    validate_batch(b)
    y = b["year"]
    old = read(DATA / f"exam_readiness_lock_{y}.json")
    if (
        digest(control) != old["baseline"]
        or report["baseline"] != old["result"]
        or report["version"] != VERSION
        or report["code"] != code()
        or report["year"] != y
        or report["day"] != day
        or report["control"] != CONTROL
        or report["batch"] != digest(b)
        or report["calibration"] != control["calibration"]
        or report["stress"] != digest(stress)
        or report["reviewed"] != digest(judged)
        or report["trials"] != digest(trials)
        or report["selection"] != summary(trials)["selection"]
        or lock != freeze(report)
        or lock["questions"] != len(b["rows"])
        or lock["predictions"]["stage154"] != old["predictions"]["integrated"]
        or lock["predictions"]["generic154"] != old["predictions"]["generic"]
    ):
        raise ValueError("unregistered experiment")
    for row, r, c in zip(b["rows"], report["records"], control["records"], strict=True):
        limits = constrain(layout_for(row), r["checks"], c["relative"])
        if limits != r["limits"] or r["arms"]["generic"] != r["generic"]["choice"]:
            raise ValueError("different constraints")
        for tag in ("graph", "integrated"):
            v = r["arms"][tag]
            if (v is not None and v not in limits["feasible"]) or (
                limits["rule_choice"] and v != limits["rule_choice"]
            ):
                raise ValueError("invalid choice")


def evaluate(b, control, report, judged, keys, labels, omit=()):
    rs = [
        dict(
            c,
            arms=dict(c["arms"], **r["arms"]),
            checks=r["checks"],
            limits=r["limits"],
            decision=r["panel"],
        )
        for c, r in zip(control["records"], report["records"], strict=True)
    ]
    m = metrics(b["rows"], rs, keys, labels, omit)
    choices = {k: [r["arms"][k] for r in rs] for k in ARMS}
    scores = {}
    for k, values in choices.items():
        v = totals(values, keys, omit)
        v.pop("passed")
        scores[k] = dict(v, accuracy_answered=pct(v["correct"], v["answered"]))
    changes = {
        a + "_to_" + z: paired(choices[a], choices[z], keys, omit)
        for a, z in (
            ("stage154", "integrated"),
            ("generic154", "generic"),
            ("graph", "integrated"),
            ("reread", "integrated"),
        )
    }
    counts = Counter()
    readings = {x["claim"]: x for x in judged["records"]}
    for i, (row, r, key) in enumerate(zip(b["rows"], report["records"], keys, strict=True), 1):
        if i in omit:
            continue
        counts["generic_confirmed"] += r["generic"]["limits"]["known"]
        counts["allegation_pairs"] += sum(bool(c["allegations"]) for c in r["trace"]["claims"])
        counts["history_events"] += len(r["trace"]["history"]["events"])
        for c, paths, y in zip(
            r["checks"], r["paths"], implied_labels(row, layout_for(row), key), strict=True
        ):
            counts["paths"] += len(paths)
            counts["case_paths"] += sum(bool(p["facts"]) for p in paths)
            v = readings.get(c["claim"])
            if not v or y is None:
                continue
            value, method = signal([v])
            if method == "used":
                counts["compared"] += 1
                counts["agreed"] += (value > 0) == y
    return dict(
        scores=scores,
        changes=changes,
        diagnostics=counts,
        **{
            k: m[k]
            for k in ("states", "claims", "confirmed", "coverage", "implied", "sample", "signals")
        },
    )


def grade(folder, base, out, locks):
    ready = []
    stress = read(out / "stress")
    trials = read(out / "trials-9b")
    for y in prior.YEARS:
        prior.registered(y)
        b, day = prior.paper(folder, y)
        s = str(y % 100)
        control = read(base / ("experiment" + s))
        report = read(out / ("experiment" + s))
        lock = read(locks / f"exam_transfer162_lock_{y}.json")
        judged = read(out / ("judged" + s))
        verify(b, day, control, report, lock, judged, stress, trials)
        ready.append((b, day, control, report, lock, judged))
    for b, day, control, report, lock, judged in ready:
        y = b["year"]
        raw = (folder / f"{y}.html").read_bytes()
        n = len(b["rows"])
        if (
            sha256(raw).hexdigest() != read(SPLIT)["controls"][str(y)]
            or extract(raw, n) != b["rows"]
        ):
            raise ValueError("different grading source")
        args = (
            b,
            control,
            report,
            judged,
            key_marks(raw, n),
            audit_labels(prior.corpus(folder, day), y),
        )
        save(
            out / f"score{y%100}",
            dict(
                year=y,
                role="development_regression",
                lock=digest(lock),
                review=REVIEW_PIN,
                all=evaluate(*args),
                distinct=evaluate(*args, b["overlaps"]),
            ),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("folder", "base", "out", "locks"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    grade(a.folder, a.base, a.out, a.locks)
