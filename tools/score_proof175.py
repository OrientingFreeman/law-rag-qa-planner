"""Verify both manifests before grading. Annotations are visible only in this process."""

import argparse
from pathlib import Path
from collections import Counter
from hashlib import sha256
from .run_proof175 import (
    ARMS,
    prior,
    DATA,
    freeze,
    read,
    save,
    digest,
    complete,
    layout_for,
    truth,
    PINS,
    fingerprint,
    inventory,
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
from law_rag.reasoning.exam_claim_audit import annotations


def verify(b, day, prev, r, lock, packet):
    y = b["year"]
    old = read(DATA / f"exam_authorities_lock_{y}.json")
    if (
        r["year"] != y
        or r["version"] != 175
        or r["code"] != fingerprint()
        or r["day"] != day
        or r["batch"] != digest(b)
        or r["reference"] != digest(prev)
        or r["reference"] != old["result"]
        or r["certificates"] != PINS[y]
        or freeze(r) != lock
        or r["packet"] != digest(packet)
        or lock["predictions"]["complete170"] != old["predictions"]["complete170"]
        or inventory(r["records"]) != r["audit"]
        or len(packet) != r["audit"]["count"]
    ):
        raise ValueError("different experiment")
    tickets = {x["id"]: x for x in packet}
    for row, record, original in zip(b["rows"], r["records"], prev["records"], strict=True):
        layout = layout_for(row)
        for name, checks in zip(
            ARMS, (original["checks"], record["pairs"], record["checks"]), strict=True
        ):
            if record["arms"][name] != complete(layout, checks, record["relative"]):
                raise ValueError("partial or unsupported verdict")
            for text, label, c, log in zip(
                layout.claims, layout.labels, checks, record["audit"], strict=True
            ):
                if digest([row[0], label, text]) != c["claim"] or c["claim"] != log["claim"]:
                    raise ValueError("wrong proposition")
                if name == "complete175":
                    payload = tickets[log["id"]]["input"]
                    if (
                        log["proofs"] != digest(c["proofs"])
                        or digest([c["claim"], payload]) != log["id"]
                    ):
                        raise ValueError("unbound evidence")


def evaluate(b, prev, r, keys, labels, review, omit=()):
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
    changes = {k: paired(choices["complete170"], choices[k], keys, omit) for k in ARMS[1:]}
    derived = []
    acquired = []
    sample = []
    expert = []
    seen = set()
    methods = Counter()
    previous = confirmed = 0
    for i, (row, ref, result, key) in enumerate(
        zip(b["rows"], prev["records"], r["records"], keys, strict=True), 1
    ):
        values = implied_labels(row, layout_for(row), key)
        for value, old, c, log in zip(
            values, ref["checks"], result["checks"], result["audit"], strict=True
        ):
            h = c["claim"]
            if h in labels:
                seen.add(h)
            if i in omit:
                continue
            v = truth(c)
            previous += truth(old) is not None
            confirmed += v is not None
            derived.append((v, value))
            if v is not None and truth(old) is None:
                acquired.append((v, value))
                methods.update(set(log["introduced"]))
            if h in labels:
                sample.append((v, labels[h]))
            if log["id"] in review:
                expert.append((v, review[log["id"]]))
    if seen != set(labels):
        raise ValueError("incomplete review")
    return dict(
        scores=scores,
        changes=changes,
        claims=len(derived),
        previous=previous,
        confirmed=confirmed,
        coverage=pct(confirmed, len(derived)),
        new_methods=methods,
        implied=agreement(derived),
        gained=agreement(acquired),
        sample=agreement(sample),
        external=agreement(expert),
    )


def grade(folder, reference, out, locks, review=None):
    ready = []
    for y in prior.YEARS:
        prior.registered(y)
        b, day = prior.paper(folder, y)
        s = str(y % 100)
        prev = read(reference / ("experiment" + s))
        r = read(out / ("experiment" + s))
        lock = read(locks / f"exam_proof175_lock_{y}.json")
        packet = read(out / ("packet" + s))
        verify(b, day, prev, r, lock, packet)
        notes = annotations(packet, read(review / ("packet" + s))) if review else {}
        ready.append((b, day, prev, r, lock, notes))
    for b, day, prev, r, lock, notes in ready:
        y = b["year"]
        n = len(b["rows"])
        raw = (folder / f"{y}.html").read_bytes()
        if (
            sha256(raw).hexdigest() != read(SPLIT)["controls"][str(y)]
            or extract(raw, n) != b["rows"]
        ):
            raise ValueError("different grading source")
        args = (b, prev, r, key_marks(raw, n), audit_labels(prior.corpus(folder, day), y), notes)
        prefix = "review_score" if review else "score"
        save(
            out / f"{prefix}{y%100}",
            dict(
                year=y,
                role="development_regression",
                lock=digest(lock),
                review=REVIEW_PIN,
                all=evaluate(*args),
                distinct=evaluate(*args, b["overlaps"]),
                sources=r["sources"],
                audit=r["audit"],
                diagnostics=r["diagnostics"],
            ),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("folder", "reference", "out", "locks"):
        p.add_argument(k, type=Path)
    p.add_argument("--review", type=Path)
    grade(**vars(p.parse_args()))
