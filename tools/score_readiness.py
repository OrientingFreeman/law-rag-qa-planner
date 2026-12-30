"""Validate both prediction locks, then grade open development batches only."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path

from .run_readiness import (
    ARMS,
    VERSION,
    POLICY,
    CONTROL,
    code_hash,
    freeze,
    validate_batch,
    prior,
    read,
    digest,
    save,
    DATA,
)
from .score_contribution import (
    totals,
    paired,
    pct,
    key_marks,
    extract,
    SPLIT,
    metrics,
    audit_labels,
    REVIEW_PIN,
)
from law_rag.reasoning.exam_readiness_audit import audit, readiness


def validate(b, day, report, lock, base, jury, stress):
    validate_batch(b)
    if (
        report["year"] != b["year"]
        or report["batch"] != digest(b)
        or report["day"] != day
        or report["version"] != VERSION
        or report["control"] != CONTROL
        or report["policy"] != POLICY
        or report["code"] != code_hash()
        or report["baseline"] != digest(base)
        or report["baseline"] != read(DATA / f'exam_synthesis_lock_{b["year"]}.json')["result"]
        or report["jury"] != digest(jury)
        or report["stress"] != digest(stress)
        or report["calibration"] != base["calibration"]
        or len(report["records"]) != len(b["rows"])
        or freeze(report) != lock
    ):
        raise ValueError("changed experiment or settings")
    for r, old in zip(report["records"], base["records"], strict=True):
        if (
            r["arms"]["stage148"] != old["arms"]["integrated"]
            or r["arms"]["rules"] != old["limits"]["rule_choice"]
            or r["arms"]["generic_rules"] != r["generic"]["limits"]["rule_choice"]
            or r["arms"]["generic"] != r["generic"]["choice"]
        ):
            raise ValueError("invalid comparator")
        limits = old["limits"]
        for arm in ("integrated", "law", "case", "no_direct"):
            v = r["arms"][arm]
            if (v is not None and v not in limits["feasible"]) or (
                limits["rule_choice"] and v != limits["rule_choice"]
            ):
                raise ValueError("bypassed proof")


def evaluate(batch, base, report, jury, keys, labels, omit=()):
    records = [
        dict(old, arms=dict(old["arms"], **r["arms"]), panel=r["panel"], decision=r["panel"])
        for old, r in zip(base["records"], report["records"], strict=True)
    ]
    evidence = metrics(batch["rows"], records, keys, labels, omit)
    choices = {arm: [r["arms"][arm] for r in records] for arm in ARMS}
    scores = {}
    for arm, values in choices.items():
        v = totals(values, keys, omit)
        v.pop("passed")
        n = v["questions"]
        v.update(
            abstained=n - v["answered"],
            accuracy_answered=pct(v["correct"], v["answered"]),
            target_80=v["correct"] * 5 >= 4 * n,
        )
        scores[arm] = v
    changes = {
        a + "_to_" + b: paired(choices[a], choices[b], keys, omit)
        for a, b in (
            ("direct", "rag"),
            ("rag", "integrated"),
            ("stage148", "integrated"),
            ("no_direct", "integrated"),
            ("generic", "integrated"),
            ("law", "integrated"),
            ("case", "integrated"),
        )
    }
    cohort = [r for i, r in enumerate(report["records"], 1) if i not in omit]
    return dict(
        scores=scores,
        changes=changes,
        routes=Counter(r["panel"]["method"] for r in cohort),
        generic_confirmed=sum(r["generic"]["limits"]["known"] for r in cohort),
        audit=audit(batch["rows"], records, jury["records"], keys, omit),
        **{
            k: evidence[k]
            for k in ("states", "claims", "confirmed", "coverage", "implied", "sample")
        },
    )


def grade(folder, baseline, out, locks):
    ready = []
    stress = read(locks / "exam_readiness_probe.json")
    for year in prior.YEARS:
        prior.registered(year)
        b, day = prior.paper(folder, year)
        s = str(year % 100)
        base = read(baseline / ("experiment" + s))
        jury = read(out / ("jury" + s))
        report = read(out / ("experiment" + s))
        lock = read(locks / f"exam_readiness_lock_{year}.json")
        validate(b, day, report, lock, base, jury, stress)
        ready.append((b, day, base, jury, report, lock))
    for b, day, base, jury, report, lock in ready:
        year = b["year"]
        raw = (folder / f"{year}.html").read_bytes()
        n = len(b["rows"])
        if (
            sha256(raw).hexdigest() != read(SPLIT)["controls"][str(year)]
            or extract(raw, n) != b["rows"]
        ):
            raise ValueError("different grading paper")
        args = (
            b,
            base,
            report,
            jury,
            key_marks(raw, n),
            audit_labels(prior.corpus(folder, day), year),
        )
        full = evaluate(*args)
        save(
            out / f"score{year%100}",
            dict(
                year=year,
                role="development_regression",
                lock=digest(lock),
                review=REVIEW_PIN,
                all=full,
                readiness=readiness(full, stress),
                distinct=evaluate(*args, b["overlaps"]),
            ),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "baseline", "out", "locks"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    grade(a.folder, a.baseline, a.out, a.locks)
