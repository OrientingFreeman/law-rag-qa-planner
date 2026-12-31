"""316. Refuse changed replays before opening development answer keys."""

import argparse
from collections import Counter
from pathlib import Path
from .run_propose316 import (
    YEARS,
    LOCK,
    METHODS,
    ARMS,
    NAMES,
    prior,
    core,
    code,
    persist,
    digest,
    private,
    readings,
)
from .score_cite310 import batch, key_marks, metrics, summarize, vector, delta
from law_rag.reasoning.propose316_engine import ceiling
from law_rag.reasoning.propose316_plan import SIZE


def validate(models, previous, out):
    lock, old = core.read(LOCK), core.read(prior.LOCK)
    if (
        YEARS != (2019, 2020)
        or lock != core.read(out / "lock316")
        or lock["version"] != 316
        or lock["role"] != "development"
        or lock["prior"] != digest(old)
        or prior.code() != old["code"]
        or lock["code"] != code()
        or set(lock["predictions"]) != {"2019", "2020"}
        or set(lock["traces"]) != set(ARMS)
    ):
        raise ValueError("unregistered run")
    plan = core.checked(models / "plan316", lock["plan"])
    if Counter(p["kind"] for p in plan.values()) != {"masked": SIZE, "implicit": SIZE}:
        raise ValueError("changed prompt sample")
    labels = readings(
        plan, {k: core.checked(models / k, h) for k, h in lock["traces"].items()}
    )
    runs = []
    for y in YEARS:
        run = core.checked(out / f"propose{y}", lock["predictions"][str(y)])
        baseline = core.checked(previous / f"cite{y}", old["predictions"][str(y)])
        if (
            run["year"] != y
            or run["batch"] != old["inputs"][str(y)]["batch"]
            or run["manifest"] != baseline["manifest"]
            or set(run["records"]) != set(NAMES)
            or any(
                run["records"][m] != baseline["records"][m]
                for m in ("310", "310_reduced")
            )
        ):
            raise ValueError("changed baseline or missing arm")
        checks = run["diagnostics"]
        keys = set(checks["decisions"])
        if (
            keys != set(checks["references"])
            or not keys <= plan.keys()
            or checks["missed"] != len(plan) - len(keys)
            or (y == YEARS[0] and checks["missed"])
        ):
            raise ValueError("changed coverage")
        for k, item in checks["decisions"].items():
            choices = item["outcomes"]
            if (
                item["kind"] != plan[k]["kind"]
                or set(choices) != set(METHODS)
                or any(tuple(choices[a]["labels"]) != labels[k][a] for a in ARMS)
                or any(
                    (v["state"] == "control") != (item["kind"] == "masked")
                    for v in choices.values()
                )
            ):
                raise ValueError("changed predictions")
        runs.append(run)
    return runs


def diagnostics(checks):
    sweep = checks["sweep"]
    result = dict(
        eligible=checks["eligible"],
        missed=checks["missed"],
        best_reachable=Counter(ceiling(states) for states in sweep.values()),
        all_titles=Counter(s for states in sweep.values() for s in states),
        vocabulary=checks["vocabulary"],
        unresolved=checks.get("unresolved", {}),
        hints=Counter(),
        fallback=0,
    )
    for kind in ("implicit", "masked"):
        result[kind] = {name: Counter() for name in METHODS}
    for k, item in checks["decisions"].items():
        ref = checks["references"][k]
        kind = item["kind"]
        result["fallback"] += int(not all(item["outcomes"]["2b"]["labels"]))
        for hint, values in item["hints"].items():
            result["hints"][hint] += int(bool(values))
        for name, value in item["outcomes"].items():
            scores = result[kind][name]
            a, b, c = value["labels"]
            scores["total"] += 1
            scores["complete"] += int(all((a, b, c)))
            scores["article_chosen"] += int(bool(c))
            scores["scope_agrees"] += int(a == ref["structure"][0])
            scores["effect_agrees"] += int(b == ref["structure"][1])
            scores["both_agree"] += int([a, b] == list(ref["structure"]))
            if kind == "masked":
                if not ref["article"]:
                    raise ValueError("missing direct anchor")
                scores["article_correct"] += int(c == ref["article"])
                scores["article_wrong"] += int(bool(c) and c != ref["article"])
            else:
                scores["state_" + value["state"]] += 1
    return result


def score(folder, models, previous, out):
    private(out)
    runs = validate(models, previous, out)
    years = {}
    combined = {k: [] for k in NAMES}
    for run in runs:
        y = run["year"]
        exam = batch(folder, y)
        if digest(exam) != run["batch"]:
            raise ValueError("changed exam")
        core.validate(exam)
        keys = key_marks((folder / f"{y}.html").read_bytes(), len(exam["rows"]))
        years[str(y)] = {}
        for name in NAMES:
            pairs = list(zip(exam["rows"], run["records"][name], keys, strict=True))
            years[str(y)][name] = metrics(pairs)
            combined[name].extend(pairs)
    return dict(
        lock=digest(core.read(LOCK)),
        years=years,
        overall={k: summarize(v) for k, v in combined.items()},
        transitions={
            name: delta(
                vector(runs, "310_reduced" if name.endswith("_reduced") else "310"),
                vector(runs, name),
            )
            for name in NAMES
            if not name.startswith("310")
        },
        sources={str(r["year"]): diagnostics(r["diagnostics"]) for r in runs},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "models", "previous", "out"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = score(**vars(args))
    persist(args.out / "scores316", result)
    print(result["overall"]["9b"], result["transitions"])
