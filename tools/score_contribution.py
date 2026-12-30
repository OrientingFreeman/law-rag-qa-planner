"""Grade a precommitted experiment. The inference process must never import this module."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from law_rag.reasoning.exam_diagnostics import implied_labels, diagnose
from law_rag.reasoning.exam_independent import truth
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.exam_decisions import layout_for
from law_rag.reasoning.exam_requirement_alignment import usable
from tools.exam_contribution import CONTROL, DATA, ARMS, freeze, paper, corpus, read, save
from tools.live_results import totals
from tools.score_hybrid import paired
from tools.prepare_reasoning import SPLIT, extract, validate
from tools.reasoning_pairs import key_marks

REVIEW_PIN = "ae49d6b60757a4bb63d82204a0623999ca80a4a4e2b462a7e5effe0ba625f9ba"


def audit_labels(engine, year):
    sample = read(DATA / "exam_contribution_review.json")
    if digest(sample) != REVIEW_PIN:
        raise ValueError("review set changed")
    labels = {}
    for item in sample[str(year)]:
        for k, h in item["sources"].items():
            u = engine.sources[k]
            if u.day > engine.day or not usable(engine.bank, u) or digest([u.day, u.text]) != h:
                raise ValueError("review source changed")
        if item["claim"] in labels or not item["sources"] or type(item["value"]) is not bool:
            raise ValueError("invalid review")
        labels[item["claim"]] = item["value"]
    return labels


def pct(n, d):
    return round(n * 100 / d, 2) if d else None


def agreement(pairs):
    labelled = [(a, b) for a, b in pairs if b is not None]
    compared = [(a, b) for a, b in labelled if a is not None]
    correct = sum(a == b for a, b in compared)
    n = len(compared)
    return dict(
        labelled=len(labelled),
        compared=n,
        correct=correct,
        incorrect=n - correct,
        abstained=len(labelled) - n,
        accuracy=pct(correct, n),
        error_rate=pct(n - correct, n),
        coverage=pct(n, len(labelled)),
        correct_over_labelled=pct(correct, len(labelled)),
    )


def metrics(rows, records, keys, review, omit=()):
    choices = {arm: [r["arms"][arm] for r in records] for arm in ARMS}
    scores = {}
    for arm, picks in choices.items():
        stats = totals(picks, keys, omit)
        stats.pop("passed")
        n = stats["questions"]
        stats.update(
            abstained=n - stats["answered"],
            accuracy_answered=pct(stats["correct"], stats["answered"]),
            target_80=stats["correct"] * 5 >= n * 4,
        )
        scores[arm] = stats
    changes = {
        a + "_to_" + b: paired(choices[a], choices[b], keys, omit)
        for a, b in (
            ("direct", "rag"),
            ("rag", "screened_rag"),
            ("screened_rag", "integrated"),
            ("rag", "integrated"),
            ("stage115", "integrated"),
            ("stage115", "screened_115"),
            ("screened_115", "integrated"),
        )
    }
    signals = {}
    states = Counter()
    methods = Counter()
    sources = Counter()
    derived = []
    reviewed = []
    estimates = []
    visited = set()
    for i, (row, r, key) in enumerate(zip(rows, records, keys, strict=True), 1):
        layout = layout_for(row)
        labels = implied_labels(row, layout, key)
        if (
            r["kind"] != layout.kind
            or r["arms"]["rules"] != r["limits"]["rule_choice"]
            or r["decision"]["choice"] != r["arms"]["integrated"]
        ):
            raise ValueError("decision mismatch")
        if i not in omit:
            if why := diagnose(r, labels, key):
                signals[str(i)] = why
        for j, (text, label, c, value) in enumerate(
            zip(layout.claims, layout.labels, r["checks"], labels, strict=True)
        ):
            h = digest([row[0], label, text])
            if h != c["claim"] or label != c["label"]:
                raise ValueError("different proposition")
            if h in review:
                if h in visited:
                    raise ValueError("ambiguous reviewed proposition")
                visited.add(h)
            if i in omit:
                continue
            state = truth(c)
            states[c["state"]] += 1
            sources["attached"] += c["source"] is not None
            sources["blocked_original"] += bool(c["rejected"])
            sources["reassigned"] += c["reassigned"]
            methods.update(sorted({p["method"] for p in c["proofs"]}))
            derived.append((state, value))
            if h in review:
                reviewed.append((state, review[h]))
            if state is None and "beliefs" in r["decision"]:
                prob = r["decision"]["beliefs"][j]
                estimates.append((None if prob == 0.5 else prob > 0.5, value))
    if visited != set(review):
        raise ValueError("missing review items")
    decided = states["TRUE"] + states["FALSE"]
    return dict(
        scores=scores,
        changes=changes,
        signals=signals,
        states=states,
        methods=methods,
        assignments=sources,
        claims=len(derived),
        confirmed=decided,
        coverage=pct(decided, len(derived)),
        implied=agreement(derived),
        sample=agreement(reviewed),
        model_estimates=agreement(estimates),
    )


def score(batch, report, locked, page, engine):
    year = batch["year"]
    day = validate(batch)
    meta = read(SPLIT)
    registered = read(DATA / f"exam_reasoning_lock_{year}.json")
    if (
        freeze(report) != locked
        or report["year"] != year
        or report["batch"] != digest(batch)
        or report["control"] != CONTROL
        or report["day"] != day
        or day != engine.day
        or report["audit"] != registered["audit"]
        or report["calibration"] != registered["calibration"]
        or locked["questions"] != len(batch["rows"])
    ):
        raise ValueError("invalid frozen run")
    review = audit_labels(engine, year)
    raw = page.read_bytes()
    n = len(batch["rows"])
    if sha256(raw).hexdigest() != meta["controls"][str(year)] or extract(raw, n) != batch["rows"]:
        raise ValueError("different scoring paper")
    args = (batch["rows"], report["records"], key_marks(raw, n), review)
    return dict(
        year=year,
        role="development_regression",
        lock=digest(locked),
        review=REVIEW_PIN,
        all=metrics(*args),
        distinct=metrics(*args, batch["overlaps"]),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("year", type=int, choices=(2019, 2020))
    p.add_argument("lock", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    batch, day = paper(a.folder, a.year)
    report = read(a.folder / f"experiment{a.year%100}")
    save(
        a.output,
        score(batch, report, read(a.lock), a.folder / f"{a.year}.html", corpus(a.folder, day)),
    )
