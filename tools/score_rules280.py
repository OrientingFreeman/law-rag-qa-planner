"""Access historical predictions and answer keys only after checking both registrations."""

from collections import Counter, defaultdict
from pathlib import Path
import argparse
from .run_rules280 import YEARS, LOCK, base, checked, read, code, digest, private, persist
from .score_joint190 import summarize, truth, delta
from .score_contribution import key_marks
from .prepare_rebuttal import batch
from .probes_rules280 import probes, Query


def controls(day, outputs):
    results = defaultdict(Counter)
    seen = set()
    for group, text, expected in probes():
        k = Query(text, day).key
        if k in seen or k not in outputs:
            raise ValueError("ambiguous or missing control")
        seen.add(k)
        actual = outputs[k]["value"]
        status = "pass" if actual is expected else ("miss" if actual is None else "unsafe")
        results[group][status] += 1
    if seen != set(outputs):
        raise ValueError("unexpected controls")
    return dict(results)


def validate(out):
    lock = read(LOCK)
    years = {str(y) for y in YEARS}
    if (
        YEARS != (2019, 2020)
        or read(out / "lock280") != lock
        or lock["version"] != 280
        or lock["role"] != "development"
        or lock["code"] != code()
        or set(lock["predictions"]) != years
        or set(lock["inputs"]) != years
    ):
        raise ValueError("unregistered input")
    runs = []
    for y in YEARS:
        r = checked(out / f"rules{y}", lock["predictions"][str(y)])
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
    rows = {"274": [], "280": []}
    values = {name: {} for name in rows}
    results, checks, diagnostics = {}, {}, {}
    changes = Counter()
    for run in runs:
        y = run["year"]
        paper = batch(folder, y)
        before = checked(previous / f"integrated{y}", prior["predictions"][str(y)])
        if not digest(paper) == run["batch"] == before["batch"]:
            raise ValueError("wrong exam")
        checks[str(y)] = controls(base.core.validate(paper), run["controls"])
        keys = key_marks((folder / f"{y}.html").read_bytes(), len(paper["rows"]))
        diagnostics[str(y)] = run["diagnostics"]
        results[str(y)] = {}
        for name, source in (("274", before), ("280", run)):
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
            if values["274"][k] is None:
                changes[a["review280"]["topic"] or "other", a["diagnosis"]] += 1
    return dict(
        lock=digest(read(LOCK)),
        baseline=digest(prior),
        years=results,
        overall={k: summarize(pairs) for k, pairs in rows.items()},
        transitions=delta(values["274"], values["280"]),
        diagnostics=diagnostics,
        gaps=[dict(topic=k, result=s, count=n) for (k, s), n in sorted(changes.items())],
        controls=checks,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "previous", "out"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = score(**vars(args))
    persist(args.out / "scores280", result)
    print(result["overall"], result["transitions"], result["controls"])
