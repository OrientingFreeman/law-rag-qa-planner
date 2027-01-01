"""366. Validate complete predictions, then grade and summarize evidence diagnostics."""

import argparse
from collections import Counter
from pathlib import Path
from .run_match366 import (
    ARMS,
    LOCK,
    DAYS,
    core,
    digest,
    old,
    code,
    persist,
    private,
    projection_groups,
)
from .score_port360 import (
    paper,
    batch,
    key_marks,
    delta,
    vector,
    summarize,
    implied_labels,
    truth,
)


def registered(root, mode):
    folder = root / "match366"
    lock = core.read(LOCK)
    if (
        lock != core.read(folder / "lock366")
        or lock["code"] != code()
        or lock["prior"] != digest(core.read(old.LOCK))
        or lock["version"] != 366
        or lock["role"] != "diagnostic"
        or set(lock["predictions"]) != set(map(str, DAYS))
        or mode not in {"normal", "reverse"}
    ):
        raise ValueError("unregistered run")
    pairs = []
    for y in DAYS:
        result = core.checked(folder / mode / f"match{y}", lock["predictions"][str(y)])
        before = core.checked(
            root / "port/normal" / f"port{y}",
            core.read(old.LOCK)["predictions"][str(y)],
        )
        if (
            result["year"] != y
            or result["prior"] != digest(before)
            or result["code"] != code()
            or set(result["records"]) != set(ARMS)
            or result["paper"] != before["paper"]
        ):
            raise ValueError("changed comparison")
        if any(not c["ok"] for r in result["results"] for c in r["controls"]):
            raise ValueError("invalid counterfactual")
        pairs.append((before, result))
    return pairs


def diagnostics(results):
    counts = Counter()
    bands = Counter()
    for row in results:
        if a := row["audit"]:
            counts["cohort"] += 1
            for k in ("eligible", "available", "matched", "wide_only", "parsed"):
                counts[k] += a[k]
            bands[
                (
                    "high"
                    if a["dice"] >= 7000
                    else "middle" if a["dice"] >= 4000 else "low"
                )
            ] += 1
    return dict(
        counts=counts,
        overlap=bands,
        controls=Counter(c["kind"] for r in results for c in r["controls"]),
        readings=Counter(p["method"] for r in results for p in r["matches"]),
    )


def score(folder, root, external, mode):
    pairs = registered(root, mode)
    years = {}
    for before, result in pairs:
        year = result["year"]
        if year == old.source.YEAR:
            raw = external.read_bytes()
            rows = paper(raw)
        else:
            rows = batch(folder, year)["rows"]
            raw = (folder / f"{year}.html").read_bytes()
        if digest(rows) != result["paper"]:
            raise ValueError("different paper")
        groups = list(projection_groups(rows, DAYS[year]))
        keys = key_marks(raw, len(rows))
        transitions = {}
        scores = {}
        for name in ARMS:
            scores[name] = summarize(rows, groups, result["records"][name], keys)
            prev = "reduced" if name == "augmented" else name
            transitions[name] = delta(vector([before], prev), vector([result], name))
        previous = vector([before], "full")
        added = Counter()
        for row, (task, _), rec, key in zip(
            rows, groups, result["records"]["full"], keys, strict=True
        ):
            for c, gold in zip(
                rec["checks"], implied_labels(row, task.layout, key), strict=True
            ):
                if previous[c["claim"]] is None and truth(c) is not None:
                    added[
                        (
                            "unlabelled"
                            if gold is None
                            else "correct" if truth(c) == gold else "incorrect"
                        )
                    ] += 1
        years[str(year)] = dict(
            scores=scores,
            transitions=transitions,
            added=added,
            audit=diagnostics(result["results"]),
        )
    return dict(lock=digest(core.read(LOCK)), years=years)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("folder", "root", "external"):
        p.add_argument(n, type=Path)
    p.add_argument("mode", choices=("normal", "reverse"))
    a = p.parse_args()
    out = a.root / "match366" / a.mode
    private(out)
    persist(out / "scores366", score(**vars(a)))
