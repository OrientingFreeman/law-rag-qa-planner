"""Score two complete, frozen development runs. Do not import in inference code."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tools.run_generalization import EXTRA, POLICY, PIN, freeze, prior, read, save, digest
from tools.score_contribution import (
    REVIEW_PIN,
    audit_labels,
    metrics,
    pct,
    key_marks,
    paired,
    totals,
    extract,
    SPLIT,
)
from law_rag.reasoning.exam_independent import truth


def validate_run(batch, day, report, lock):
    reg = prior.registered(batch["year"])
    if (
        freeze(report) != lock
        or report["policy"] != POLICY
        or report["scope_registry"] != PIN
        or report["day"] != day
        or report["control"] != prior.CONTROL
        or report["batch"] != digest(batch)
        or len(batch["rows"]) != lock["questions"]
        or any(
            report[k] != reg[k]
            for k in ("year", "calibration", "audit", "screened", "direct", "proofs")
        )
    ):
        raise ValueError("different prediction lock or controls")
    for r in report["records"]:
        if r["decision"] != r["decisions"]["integrated"] or r["limits"] != r["decision"]["limits"]:
            raise ValueError("main decision mismatch")
        for tag in ("integrated", "without_review", "without_chains"):
            d = r["decisions"][tag]
            rules = "rules" if tag == "integrated" else tag + "_rules"
            if d["choice"] != r["arms"][tag] or d["limits"]["rule_choice"] != r["arms"][rules]:
                raise ValueError("ablation mismatch")


def evaluate(batch, records, answers, labels, omit=()):
    result = metrics(batch["rows"], records, answers, labels, omit)

    def picks(name):
        return [r["arms"][name] for r in records]

    for name in EXTRA:
        value = totals(picks(name), answers, omit)
        value.pop("passed")
        n = value["questions"]
        value.update(
            abstained=n - value["answered"],
            accuracy_answered=pct(value["correct"], value["answered"]),
            target_80=value["correct"] * 5 >= n * 4,
        )
        result["scores"][name] = value
    for a, b in (
        ("stage131", "integrated"),
        ("rules131", "rules"),
        ("without_review", "integrated"),
        ("without_chains", "integrated"),
    ):
        result["changes"][a + "_to_" + b] = paired(picks(a), picks(b), answers, omit)
    cohort = [r for i, r in enumerate(records, 1) if i not in omit]
    result["routes"] = Counter(r["decision"]["method"] for r in cohort)
    changes = Counter()
    channels = Counter()
    for r in cohort:
        for prev, c in zip(r["states131"], r["checks"], strict=True):
            a, b = truth(dict(state=prev)), truth(c)
            if a is not None or b is not None:
                changes[
                    (
                        "new"
                        if a is None
                        else "withdrawn" if b is None else "retained" if a == b else "reversed"
                    )
                ] += 1
            channels.update(
                sorted({channel for h in c["retrieval"]["hits"] for channel in h["channels"]})
            )
    result["proof_transitions"] = changes
    result["query_coverage"] = channels
    result["confirmed_without_review"] = sum(
        r["decisions"]["without_review"]["limits"]["known"] for r in cohort
    )
    result["confirmed_without_chains"] = sum(
        r["decisions"]["without_chains"]["limits"]["known"] for r in cohort
    )
    return result


def grade(folder, out, locks):
    ready = []
    for year in prior.YEARS:
        batch, day = prior.paper(folder, year)
        report = read(out / f"experiment{year%100}")
        lock = read(locks / f"exam_generalization_lock_{year}.json")
        validate_run(batch, day, report, lock)
        ready.append((batch, day, report, lock))
    for batch, day, report, lock in ready:
        year = batch["year"]
        raw = (folder / f"{year}.html").read_bytes()
        n = len(batch["rows"])
        if (
            sha256(raw).hexdigest() != read(SPLIT)["controls"][str(year)]
            or extract(raw, n) != batch["rows"]
        ):
            raise ValueError("different scoring paper")
        args = (
            batch,
            report["records"],
            key_marks(raw, n),
            audit_labels(prior.corpus(folder, day), year),
        )
        result = dict(
            year=year,
            role="development_regression",
            lock=digest(lock),
            review=REVIEW_PIN,
            all=evaluate(*args),
            distinct=evaluate(*args, batch["overlaps"]),
            mutations=report["mutations"],
        )
        save(out / f"score{year%100}", result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "out", "locks"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    grade(a.folder, a.out, a.locks)
