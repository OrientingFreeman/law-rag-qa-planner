"""Grade both locked development predictions together, after answer-free replay."""

import argparse
from collections import Counter
from pathlib import Path
from hashlib import sha256
from tools.run_synthesis import ARMS148, ARMS, PIN, POLICY, freeze, prior, read, save, digest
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
from law_rag.reasoning.exam_scope_review import PIN as SCOPE_PIN
from law_rag.reasoning.exam_decisions import layout_for
from law_rag.reasoning.exam_synthesis import recompute


def validate_run(batch, day, report, lock):
    reg = prior.registered(batch["year"])
    if (
        freeze(report) != lock
        or report["policy"] != POLICY
        or report["original_sources"] != PIN
        or report["scope_registry"] != SCOPE_PIN
        or report["day"] != day
        or report["control"] != prior.CONTROL
        or report["batch"] != digest(batch)
        or len(batch["rows"]) != lock["questions"]
        or any(
            report[k] != reg[k]
            for k in ("year", "calibration", "audit", "screened", "direct", "proofs")
        )
    ):
        raise ValueError("different locked predictions or controls")
    for row, r in zip(batch["rows"], report["records"], strict=True):
        if r["decision"] != r["decisions"]["integrated"] or r["limits"] != r["decision"]["limits"]:
            raise ValueError("wrong record")
        for tag, remove in (
            ("integrated", ()),
            ("without_opinions", ("opinion_",)),
            ("automatic", ("opinion_", "prior_paragraph_list", "application_order_effect")),
        ):
            decision = r["decisions"][tag]
            rules = "rules" if tag == "integrated" else tag + "_rules"
            if (
                decision["choice"] != r["arms"][tag]
                or decision["limits"]["rule_choice"] != r["arms"][rules]
            ):
                raise ValueError("different paired arm")
            if remove and decision["limits"] != recompute(layout_for(row), r, remove)["limits"]:
                raise ValueError("different exclusions")


def evaluate(batch, records, keys, labels, omit=()):
    result = metrics(batch["rows"], records, keys, labels, omit)

    def picks(k):
        return [r["arms"][k] for r in records]

    for k in ARMS148:
        if k in ARMS:
            continue
        v = totals(picks(k), keys, omit)
        v.pop("passed")
        n = v["questions"]
        v.update(
            abstained=n - v["answered"],
            accuracy_answered=pct(v["correct"], v["answered"]),
            target_80=v["correct"] * 5 >= n * 4,
        )
        result["scores"][k] = v
    for source in ("stage140", "automatic", "without_opinions", "rules140"):
        target = "rules" if source == "rules140" else "integrated"
        result["changes"][source + "_to_" + target] = paired(
            picks(source), picks(target), keys, omit
        )
    cohort = [r for i, r in enumerate(records, 1) if i not in omit]
    result["routes"] = Counter(r["decision"]["method"] for r in cohort)
    result["confirmed_by_arm"] = {
        tag: sum(r["decisions"][tag]["limits"]["known"] for r in cohort)
        for tag in ("automatic", "without_opinions", "integrated")
    }
    changes = Counter()
    for r in cohort:
        for c in r["checks"]:
            a = truth(dict(state=c["state140"]))
            b = truth(c)
            if a is not None or b is not None:
                changes[
                    (
                        "new"
                        if a is None
                        else "withdrawn" if b is None else "retained" if a == b else "reversed"
                    )
                ] += 1
    result["proof_transitions"] = changes
    return result


def grade(folder, out, locks):
    ready = []
    for year in prior.YEARS:
        b, day = prior.paper(folder, year)
        report = read(out / f"experiment{year%100}")
        lock = read(locks / f"exam_synthesis_lock_{year}.json")
        validate_run(b, day, report, lock)
        ready.append((b, day, report, lock))
    for b, day, report, lock in ready:
        year = b["year"]
        raw = (folder / f"{year}.html").read_bytes()
        n = len(b["rows"])
        if (
            sha256(raw).hexdigest() != read(SPLIT)["controls"][str(year)]
            or extract(raw, n) != b["rows"]
        ):
            raise ValueError("changed grading material")
        args = (
            b,
            report["records"],
            key_marks(raw, n),
            audit_labels(prior.corpus(folder, day), year),
        )
        save(
            out / f"score{year%100}",
            dict(
                year=year,
                role="development_regression",
                lock=digest(lock),
                review=REVIEW_PIN,
                all=evaluate(*args),
                distinct=evaluate(*args, b["overlaps"]),
                mutations=report["mutations"],
            ),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("folder", "out", "locks"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    grade(a.folder, a.out, a.locks)
