"""Score two frozen development batches, with no access to keys until both pass."""

import argparse
from pathlib import Path
from hashlib import sha256
from .run_authorities import (
    ARMS,
    VERSION,
    prior,
    fingerprint,
    freeze,
    complete,
    layout_for,
    read,
    save,
    digest,
    DATA,
    truth,
)
from .score_contribution import (
    totals,
    paired,
    pct,
    key_marks,
    extract,
    SPLIT,
    agreement,
    implied_labels,
    audit_labels,
    REVIEW_PIN,
)


def verify(batch, day, base, previous, r, lock):
    y = batch["year"]
    old = read(DATA / f"exam_transfer162_lock_{y}.json")
    if (
        r["year"] != y
        or r["day"] != day
        or r["version"] != VERSION
        or r["code"] != fingerprint()
        or r["batch"] != digest(batch)
        or r["baseline"] != digest(previous)
        or r["baseline"] != old["result"]
        or digest(base) != read(DATA / f"exam_synthesis_lock_{y}.json")["result"]
        or freeze(r) != lock
        or lock["predictions"]["legacy162"] != old["predictions"]["integrated"]
    ):
        raise ValueError("unregistered experiment")
    for row, control, prev, current in zip(
        batch["rows"], base["records"], previous["records"], r["records"], strict=True
    ):
        layout = layout_for(row)
        for arm, checks in [("complete162", prev["checks"]), ("complete170", current["checks"])]:
            for text, label, c in zip(layout.claims, layout.labels, checks, strict=True):
                if c["claim"] != digest([row[0], label, text]):
                    raise ValueError("wrong proposition")
            if complete(layout, checks, control["relative"]) != current["arms"][arm]:
                raise ValueError("unverified choice")


def evaluate(batch, previous, r, keys, labels, omit=()):
    choices = {k: [row["arms"][k] for row in r["records"]] for k in ARMS}
    scores = {}
    for k, values in choices.items():
        v = totals(values, keys, omit)
        v.pop("passed")
        scores[k] = dict(
            v,
            abstained=v["questions"] - v["answered"],
            accuracy_answered=pct(v["correct"], v["answered"]),
            target_80=v["correct"] * 5 >= v["questions"] * 4,
        )
    changes = {k: paired(choices["complete162"], choices[k], keys, omit) for k in ARMS[2:]}
    implied = []
    reviewed = []
    diagnostic = []
    seen = set()
    partial = rule_count = legacy_only = confirmed = 0
    for i, (row, prev, current, key) in enumerate(
        zip(batch["rows"], previous["records"], r["records"], keys, strict=True), 1
    ):
        official = implied_labels(row, layout_for(row), key)
        if i not in omit:
            rule_count += prev["limits"]["rule_choice"] is not None
            partial += (
                prev["limits"]["rule_choice"] is not None and current["arms"]["complete162"] is None
            )
            legacy_only += (
                current["arms"]["legacy162"] == key and current["arms"]["complete162"] is None
            )
        for c, view, value in zip(current["checks"], current["reviews"], official, strict=True):
            h = c["claim"]
            if h in labels:
                if h in seen:
                    raise ValueError("duplicate review")
                seen.add(h)
            if i in omit:
                continue
            confirmed += truth(c) is not None
            implied.append((truth(c), value))
            if h in labels:
                reviewed.append((truth(c), labels[h]))
            diagnostic.append((view["advice"], value))
    if seen != set(labels):
        raise ValueError("incomplete review")
    return dict(
        scores=scores,
        changes=changes,
        claims=len(implied),
        confirmed=confirmed,
        coverage=pct(confirmed, len(implied)),
        legacy_rule_answers=rule_count,
        legacy_rules_without_full_proof=partial,
        legacy_correct_without_full_proof=legacy_only,
        implied=agreement(implied),
        sample=agreement(reviewed),
        model_diagnostic=agreement(diagnostic),
    )


def grade(folder, baseline, last, out, locks):
    ready = []
    for y in prior.YEARS:
        prior.registered(y)
        b, day = prior.paper(folder, y)
        name = f"experiment{y%100}"
        prev = read(last / name)
        r = read(out / name)
        lock = read(locks / f"exam_authorities_lock_{y}.json")
        verify(b, day, read(baseline / name), prev, r, lock)
        ready.append((b, day, prev, r, lock))
    for b, day, prev, r, lock in ready:
        y = b["year"]
        n = len(b["rows"])
        raw = (folder / f"{y}.html").read_bytes()
        if (
            sha256(raw).hexdigest() != read(SPLIT)["controls"][str(y)]
            or extract(raw, n) != b["rows"]
        ):
            raise ValueError("different grading source")
        args = (b, prev, r, key_marks(raw, n), audit_labels(prior.corpus(folder, day), y))
        diagnostics = {k: v for k, v in r["diagnostics"].items() if k != "queue"}
        save(
            out / f"score{y%100}",
            dict(
                year=y,
                role="development_regression",
                lock=digest(lock),
                review=REVIEW_PIN,
                all=evaluate(*args),
                distinct=evaluate(*args, b["overlaps"]),
                inventory=r["inventory"],
                textbook=r["textbook"],
                diagnostics=diagnostics,
            ),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("folder", "baseline", "last", "out", "locks"):
        p.add_argument(k, type=Path)
    grade(**vars(p.parse_args()))
