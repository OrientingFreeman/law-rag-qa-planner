"""Access historical predictions and answer keys only after checking both registrations."""

from collections import Counter, defaultdict
from pathlib import Path
import argparse
from .run_cases286 import YEARS, LOCK, base, checked, read, code, digest, private, persist
from .score_joint190 import summarize, truth, delta
from .score_contribution import key_marks
from .prepare_rebuttal import batch
from .score_rules280 import controls


def grade_variants(run):
    by_claim = {a["claim"]: a["query"] for a in run["audit"]}
    baseline = {by_claim[c["claim"]]: truth(c) for row in run["records"] for c in row["checks"]}
    totals = defaultdict(Counter)
    for v in run["variants"].values():
        group = v["group"]
        parent = baseline[v["parent"]]
        if group in ("act_required", "content_optional", "act_optional", "content_required"):
            kind, expected = "explicit_purpose", group in ("act_optional", "content_required")
        elif group.endswith("_guard") or (
            parent is None and group in ("time", "rename", "rewrite", "medium")
        ):
            kind, expected = "guard", None
        else:
            if parent is None:
                raise ValueError("unproved probe parent")
            if group == "reverse":
                kind, expected = "opposite", not parent
            elif group in ("rename", "amount", "time", "medium", "rewrite"):
                kind, expected = "invariant", parent
            else:
                raise ValueError("unknown variant type")
        totals[kind]["pass" if v["value"] is expected else "fail"] += 1
    return dict(totals)


def validate(out):
    lock = read(LOCK)
    years = {str(y) for y in YEARS}
    if (
        YEARS != (2019, 2020)
        or read(out / "lock286") != lock
        or lock["version"] != 286
        or lock["role"] != "development"
        or lock["code"] != code()
        or set(lock["predictions"]) != years
        or set(lock["inputs"]) != years
    ):
        raise ValueError("unregistered input")
    runs = []
    for y in YEARS:
        r = checked(out / f"cases{y}", lock["predictions"][str(y)])
        if r["year"] != y or r["batch"] != lock["inputs"][str(y)]["batch"]:
            raise ValueError("wrong cohort")
        runs.append(r)
    return runs


def score(folder, previous, out):
    private(out)
    runs = validate(out)
    prior = read(base.LOCK)
    if prior["inputs"] != read(LOCK)["inputs"] or prior["code"] != base.code():
        raise ValueError("changed comparison")
    rows = {"280": [], "286": []}
    values = {name: {} for name in rows}
    results, checks, diagnostics = {}, {}, {}
    changes = Counter()
    for run in runs:
        y = run["year"]
        paper = batch(folder, y)
        before = checked(previous / f"rules{y}", prior["predictions"][str(y)])
        if not digest(paper) == run["batch"] == before["batch"]:
            raise ValueError("wrong exam")
        checks[str(y)] = controls(base.core.validate(paper), run["controls"])
        keys = key_marks((folder / f"{y}.html").read_bytes(), len(paper["rows"]))
        diagnostics[str(y)] = run["diagnostics"]
        results[str(y)] = {}
        for name, source in (("280", before), ("286", run)):
            pairs = list(zip(paper["rows"], source["records"], keys, strict=True))
            results[str(y)][name] = summarize(pairs)
            rows[name].extend(pairs)
            for record in source["records"]:
                for c in record["checks"]:
                    if c["claim"] in values[name]:
                        raise ValueError("duplicate claim")
                    values[name][c["claim"]] = truth(c)
        for a in run["audit"]:
            k = a["claim"]
            if values["280"][k] is None:
                changes[a["case_review"]["reader"], a["diagnosis"]] += 1
    return dict(
        lock=digest(read(LOCK)),
        baseline=digest(prior),
        years=results,
        overall={k: summarize(pairs) for k, pairs in rows.items()},
        transitions=delta(values["280"], values["286"]),
        diagnostics=diagnostics,
        gaps=[dict(topic=k, result=s, count=n) for (k, s), n in sorted(changes.items())],
        controls=checks,
        variants={str(r["year"]): grade_variants(r) for r in runs},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "previous", "out"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = score(**vars(args))
    persist(args.out / "scores286", result)
    print(result["overall"], result["transitions"], result["controls"])
