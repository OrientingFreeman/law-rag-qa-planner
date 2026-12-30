"""Grade both frozen development exams. Model output is never passed to the exam solver."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median
from .run_isolation177 import plans, replay, prior, read, digest, persist
from .run_transfer176 import ARMS, layout_for, reference as load_reference
from .score_contribution import (
    totals,
    pct,
    SPLIT,
    extract,
    key_marks,
    agreement,
    implied_labels,
    audit_labels,
    REVIEW_PIN,
)
from law_rag.reasoning.model_isolation import ARMS as TREATMENTS
from law_rag.reasoning.evidence_panel import PANELS
from law_rag.reasoning.exam_claim_audit import annotations


def grading_rows(folder, reference, transfer, review=None):
    items = []
    for report in transfer["years"]:
        y = report["year"]
        b, r, _, _ = load_reference(folder, reference, y)
        day = r["day"]
        if report["reference"] != digest(r):
            raise ValueError("different predictions")
        n = len(b["rows"])
        raw = (folder / f"{y}.html").read_bytes()
        if (
            sha256(raw).hexdigest() != read(SPLIT)["controls"][str(y)]
            or extract(raw, n) != b["rows"]
        ):
            raise ValueError("changed grading input")
        labels = audit_labels(prior.corpus(folder, day), y)
        file = "packet" + str(y % 100)
        external = annotations(read(reference / file), read(review / file)) if review else {}
        seen = set()
        for i, (text, row, proof, key) in enumerate(
            zip(b["rows"], r["records"], report["records"], key_marks(raw, n), strict=True), 1
        ):
            expected = implied_labels(text, layout_for(text), key)
            claims = []
            for log, v in zip(row["audit"], expected, strict=True):
                tag = log["id"]
                h = log["claim"]
                if h in labels:
                    seen.add(h)
                claims.append(
                    dict(
                        tag=tag,
                        expected=v,
                        sample=labels.get(h),
                        review=external.get(tag),
                        state=log["after"],
                        signal=log["before"],
                    )
                )
            items.append(
                dict(year=y, distinct=i not in b["overlaps"], key=key, proof=proof, claims=claims)
            )
        if seen != set(labels):
            raise ValueError("incomplete sample")
    return items


def ablations(items):
    scores = {}
    for name in ARMS:
        v = totals([r["proof"]["answers"][name] for r in items], [r["key"] for r in items])
        v.pop("passed")
        pairs = [
            (p, c)
            for r in items
            for p, c in zip(r["proof"]["claims"][name], r["claims"], strict=True)
        ]
        n = sum(p is not None for p, c in pairs)
        scores[name] = dict(
            **v,
            abstained=v["questions"] - v["answered"],
            target_80=5 * v["correct"] >= 4 * v["questions"],
            confirmed=n,
            claims=len(pairs),
            coverage=pct(n, len(pairs)),
            **{
                k: agreement([(p, c[k]) for p, c in pairs])
                for k in ("expected", "sample", "review")
            },
        )
    return scores


def rating(v):
    return {"true": True, "false": False, "conditional": None, "insufficient": None}[v]


def changes(left, right, labels):
    if left.keys() != right.keys() or right.keys() != labels.keys():
        raise ValueError("unpaired claims")
    a = b = changed = 0
    for tag, c in labels.items():
        v = c["expected"]
        if v is None:
            continue
        x, y = left[tag]["label"], right[tag]["label"]
        changed += x != y
        a += rating(x) != v and rating(y) == v
        b += rating(x) == v and rating(y) != v
    return dict(gained=a, lost=b, net=a - b, changed=changed)


def metrics(rows, arm, labels):
    table = {r["id"]: r for r in rows if r["arm"] == arm and r["id"] in labels}
    if (
        not labels
        or table.keys() != labels.keys()
        or len(table) != sum(r["arm"] == arm and r["id"] in labels for r in rows)
    ):
        raise ValueError("different model coverage")
    observed = [(rating(table[t]["label"]), c) for t, c in labels.items()]
    score = agreement([(v, c["expected"]) for v, c in observed])
    score.update(
        true_labels=sum(c["expected"] is True for v, c in observed),
        false_labels=sum(c["expected"] is False for v, c in observed),
        correct_true=sum(v is True and c["expected"] is True for v, c in observed),
        correct_false=sum(v is False and c["expected"] is False for v, c in observed),
        count=len(observed),
        unlabelled=len(observed) - score["labelled"],
        distribution=Counter(r["label"] for r in table.values()),
        predicted_true_on_false=sum(v is True and c["expected"] is False for v, c in observed),
        predicted_false_on_true=sum(v is False and c["expected"] is True for v, c in observed),
        external=agreement([(v, c["review"]) for v, c in observed]),
        tokens=sum(r["tokens"] for r in table.values()),
        seconds=round(sum(r["seconds"] for r in table.values()), 3),
        median_seconds=median(r["seconds"] for r in table.values()),
    )
    return table, score


def compare(rows, arms, labels):
    tables = {}
    scores = {}
    for arm in arms:
        tables[arm], scores[arm] = metrics(rows, arm, labels)
    deltas = {a + "_" + b: changes(tables[a], tables[b], labels) for a, b in zip(arms, arms[1:])}
    return dict(arms=scores, paired=deltas)


def grade(folder, reference, out, manifest, review=None):
    transfer, results, lock = replay(folder, reference, out)
    if read(manifest) != lock:
        raise ValueError("unregistered run")
    items = grading_rows(folder, reference, transfer, review)
    labels = {
        c["tag"]: c for r in items for c in r["claims"] if c["state"] in ("UNKNOWN", "CONDITIONAL")
    }
    subset = {tag: labels[tag] for tag in PANELS}
    groups = {"all": items, "distinct": [r for r in items if r["distinct"]]}
    groups.update({str(y): [r for r in items if r["year"] == y] for y in prior.YEARS})
    stats = sum((Counter(v["stats"]) for v in transfer["years"]), Counter())
    sizes = [v["size"] for r in items for v in r["proof"]["folds"]]
    report = dict(
        version=177,
        role=lock["role"],
        lock=digest(lock),
        review_pin=REVIEW_PIN,
        transfer=dict(
            scores={k: ablations(rows) for k, rows in groups.items()},
            stats=stats,
            comparison_pool=[min(sizes), median(sizes), max(sizes)],
            guards=transfer["guards"],
            fresh=agreement(
                [
                    (v, c["expected"])
                    for r in items
                    for v, c in zip(r["proof"]["fresh"], r["claims"], strict=True)
                ]
            ),
            synthetic=transfer["synthetic"],
            located=transfer["located"],
            purged_cases=transfer["purged_cases"],
        ),
        open=compare(results["9b"], "AB", labels),
        panel={name: compare(rows, TREATMENTS, subset) for name, rows in results.items()},
    )
    shared = plans(reference, out)["2b"]
    material = {(j["id"], j["arm"]): j["prompt"] for j in shared}
    same = {t: subset[t] for t in subset if material[t, "B"] == material[t, "C"]}
    changed = {}
    for name, rows in results.items():
        table = {(r["id"], r["arm"]): r["label"] for r in rows}
        changed[name] = sum(table[t, "B"] != table[t, "C"] for t in same)
    report["same_B_C"] = dict(count=len(same), changed=changed)
    report["signals"] = {
        k: compare(results["9b"], "AB", {tag: c for tag, c in labels.items() if c["signal"] == k})
        for k in sorted({c["signal"] for c in labels.values()})
    }
    persist(out / ("review_score" if review else "score"), report)
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("folder", "reference", "out", "manifest"):
        p.add_argument(k, type=Path)
    p.add_argument("--review", type=Path)
    grade(**vars(p.parse_args()))
