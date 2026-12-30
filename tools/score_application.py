"""Validate both prediction locks before opening either scoring key."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tools.run_application import (
    YEARS,
    EXTRA,
    CONTROL,
    SOURCE_PIN,
    freeze,
    registered,
    paper,
    corpus,
    read,
    save,
    digest,
)
from law_rag.reasoning.exam_independent import truth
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


def validate_run(batch, day, report, lock):
    reg = registered(batch["year"])
    if (
        freeze(report) != lock
        or report["policy"] != "application.131"
        or report["registry"] != SOURCE_PIN
        or report["day"] != day
        or report["control"] != CONTROL
        or report["batch"] != digest(batch)
        or len(batch["rows"]) != lock["questions"]
        or any(
            report[k] != reg[k]
            for k in ("year", "calibration", "audit", "screened", "direct", "proofs")
        )
    ):
        raise ValueError("different prediction lock or controls")
    for r in report["records"]:
        if (
            r["decision"]["limits"] != r["limits"]
            or r["unguarded"]["choice"] != r["arms"]["unguarded"]
            or r["without_holdings"]["choice"] != r["arms"]["without_holdings"]
            or r["without_holdings"]["limits"]["rule_choice"] != r["arms"]["rules_without_holdings"]
        ):
            raise ValueError("paired decision mismatch")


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
        ("stage123", "integrated"),
        ("unguarded", "integrated"),
        ("without_holdings", "integrated"),
        ("rules123", "rules"),
        ("rules_without_holdings", "rules"),
    ):
        result["changes"][a + "_to_" + b] = paired(picks(a), picks(b), answers, omit)
    cohort = [r for i, r in enumerate(records, 1) if i not in omit]
    result["prompts"] = Counter(r["decision"]["prompt"] for r in cohort)
    result["routes"] = Counter(r["decision"]["method"] for r in cohort)
    result["confirmed_without_holdings"] = sum(
        r["without_holdings"]["limits"]["known"] for r in cohort
    )
    result["withheld_edges"] = sum(c["withheld"] for r in cohort for c in r["checks"])
    transitions = Counter()
    for r in cohort:
        for prior, c in zip(r["states123"], r["checks"], strict=True):
            a = truth(dict(state=prior))
            b = truth(c)
            if a is None and b is None:
                continue
            transitions[
                (
                    "new"
                    if a is None
                    else "withdrawn" if b is None else "retained" if a == b else "reversed"
                )
            ] += 1
    result["proof_transitions"] = transitions
    return result


def grade(folder, out, locks):
    ready = []
    for year in YEARS:
        batch, day = paper(folder, year)
        report = read(out / f"experiment{year%100}")
        lock = read(locks / f"exam_application_lock_{year}.json")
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
        args = batch, report["records"], key_marks(raw, n), audit_labels(corpus(folder, day), year)
        result = dict(
            year=year,
            role="development_regression",
            lock=digest(lock),
            review=REVIEW_PIN,
            all=evaluate(*args),
            distinct=evaluate(*args, batch["overlaps"]),
        )
        save(out / f"score{year%100}", result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "out", "locks"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    grade(a.folder, a.out, a.locks)
