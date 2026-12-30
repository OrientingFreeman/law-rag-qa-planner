"""Score predictions only after validating the joint manifest. Never modify the proof vector."""

from pathlib import Path
from collections import Counter
import argparse

from .run_rebuttal181 import replay, read, digest, persist, layout_for
from .prepare_rebuttal import batch
from .score_contribution import totals, agreement, implied_labels, key_marks, pct
from law_rag.reasoning.exam_independent import truth
from law_rag.reasoning.model_isolation import LABELS
from law_rag.reasoning.label_balance import ORDERS


def aggregate(rows):
    calls = [r for rec, key in rows for r in rec["audit"]]
    vectors = [c for rec, key in rows for c in rec["checks"]]
    counts = Counter()
    for report in calls:
        counts["blocked"] += report["blocked"]
        counts["challenges"] += bool(report["proposal"])
        counts["verified_exceptions"] += any("witness" in p for p in report["proofs"])
        counts["supported"] += any(p["truth"] for p in report["proofs"])
        counts["refuted"] += any(not p["truth"] for p in report["proofs"])
        counts["both"] += len({p["truth"] for p in report["proofs"]}) == 2
        counts["different_opposition"] += bool(
            set(report["channels"]["opposition"]) - set(report["channels"]["support"])
        )
        counts["exception_hits"] += bool(report["channels"]["exceptions"])
        counts["eligible"] += any(c["eligible"] for c in report["candidates"])
    top = Counter(k for r in calls if r["candidates"] for k in r["candidates"][0]["differences"])
    outcome = totals([r["answer"] for r, k in rows], [k for r, k in rows])
    outcome.pop("passed")
    return dict(
        **outcome,
        claims=len(vectors),
        confirmed=sum(truth(c) is not None for c in vectors),
        conflicts=sum(c["state"] == "CONFLICT" for c in vectors),
        diagnostic=counts,
        top_differences=top,
    )


def labels(folder, runs):
    result = {}
    by_year = {}
    all_rows = []
    for r in runs:
        y = r["year"]
        b = batch(folder, y)
        if digest(b) != r["batch"]:
            raise ValueError("different paper")
        keys = key_marks((folder / f"{y}.html").read_bytes(), len(b["rows"]))
        pairs = list(zip(r["records"], keys, strict=True))
        by_year[str(y)] = dict(aggregate(pairs), sources=r["units"], eligible_sources=r["eligible"])
        all_rows.extend(pairs)
        for row, (record, key) in zip(b["rows"], pairs, strict=True):
            layout = layout_for(row)
            for t, label, c, value in zip(
                layout.claims,
                layout.labels,
                record["checks"],
                implied_labels(row, layout, key),
                strict=True,
            ):
                tag = digest([row[0], label, t])
                if c["claim"] != tag or tag in result:
                    raise ValueError("invalid proposition")
                result[tag] = (truth(c), value)
    stats = aggregate(all_rows)
    stats["agreement"] = agreement(list(result.values()))
    stats["false_labels"] = sum(y is False for x, y in result.values())
    stats["correct_false"] = sum(x is False and y is False for x, y in result.values())
    return dict(years=by_year, overall=stats), {tag: y for tag, (x, y) in result.items()}


def breakdown(pairs):
    correct = sum(x == y for x, y in pairs)
    outcomes = Counter(x for x, y in pairs)
    return dict(
        total=len(pairs), correct=correct, percent=pct(correct, len(pairs)), distribution=outcomes
    )


def audit(pairs):
    if not pairs:
        raise ValueError("empty diagnostic")
    output = {}
    for i in range(len(ORDERS)):
        output[f"order_{i}"] = breakdown([(r["votes"][i], v) for r, v in pairs])
    for name in ("pooled", "stable"):
        output[name] = breakdown([(r[name], v) for r, v in pairs])
    output["swap_changes"] = sum(r["votes"][0] != r["votes"][1] for r, v in pairs)
    output["same_token"] = sum(
        "tie" not in r["votes"]
        and len(
            {
                order.index(LABELS.index(vote))
                for vote, order in zip(r["votes"], ORDERS, strict=True)
            }
        )
        == 1
        for r, v in pairs
    )
    return output


def model_metrics(report, expected):
    real = []
    controls = []
    gold = dict(
        positive="true",
        paraphrase="true",
        negative="false",
        conditional="conditional",
        insufficient="insufficient",
    )
    for r in report["outputs"]:
        if r["claim"] is None:
            controls.append((r, gold[r["id"].split("-")[-1]]))
        else:
            v = expected[r["claim"]]
            if type(v) is not bool:
                raise ValueError("panel needs independent label")
            real.append((r, "true" if v else "false"))
    result = dict(development=audit(real), synthetic=audit(controls))
    result["development_by_label"] = {
        name: {
            label: Counter(
                (r["votes"][0] if name == "original" else r[name]) for r, v in real if v == label
            )
            for label in ("true", "false")
        }
        for name in ("original", "pooled", "stable")
    }
    by_tag = {r["id"]: r for r, v in controls}
    result["contrasts"] = {}
    for method in ("original", "pooled", "stable"):
        counts = Counter()
        for tag, r in by_tag.items():
            if not tag.endswith("-positive"):
                continue

            def prediction(kind):
                peer = by_tag[tag.removesuffix("positive") + kind]
                return peer["votes"][0] if method == "original" else peer[method]

            counts["pairs"] += 1
            counts["preserved_true"] += prediction("positive") == prediction("paraphrase") == "true"
            counts["correct_reversal"] += (
                prediction("positive") == "true" and prediction("negative") == "false"
            )
        result["contrasts"][method] = counts
    result["probes"] = {
        k: dict(
            pooled=breakdown([(r["pooled"], v) for r, v in controls if r["id"].endswith("-" + k)]),
            stable=breakdown([(r["stable"], v) for r, v in controls if r["id"].endswith("-" + k)]),
        )
        for k in gold
    }
    return result


def grade(folder, out, manifest, base=None):
    lock, runs, reports = replay(folder, out, base)
    if read(manifest) != lock:
        raise ValueError("manifest mismatch")
    scores, expected = labels(folder, runs)
    metrics = {k: model_metrics(v, expected) for k, v in reports.items()}
    result = dict(
        role=lock["role"],
        lock=digest(lock),
        scores=scores,
        models=metrics,
        controls=runs[-1]["controls"],
    )
    persist(out / (lock["role"] + "_scores"), result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("folder", "out", "manifest"):
        p.add_argument(k, type=Path)
    p.add_argument("--base", type=Path)
    grade(**vars(p.parse_args()))
