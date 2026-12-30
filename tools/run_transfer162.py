"""Paired, answer-free development replay. No held-out batch is accepted."""

import argparse
from collections import Counter
from pathlib import Path
from hashlib import sha256
from .collect_stages import controls, generate, prior, read, save, DATA, digest, CONTROL
from .run_readiness import fusion, generic, validate_batch, CALIBRATION
from law_rag.reasoning.exam_trial_metrics import validate, fit
from law_rag.reasoning.exam_case_transfer import apply, extend
from law_rag.reasoning.exam_router import route
from law_rag.reasoning.exam_decisions import layout_for
from law_rag.reasoning.exam_panel import combine, signal

VERSION = "transfer.162"
ARMS = (
    "stage154",
    "integrated",
    "generic154",
    "generic",
    "graph",
    "rules",
    "generic_rules",
    "reread",
    "rag",
    "direct",
)


def code():
    root = Path(__file__).resolve().parents[1]
    files = list((root / "law_rag/reasoning").glob("exam_*.py"))
    for pattern in (
        "*transfer162.py",
        "*readiness.py",
        "collect_stages.py",
        "collect_trials.py",
        "run_synthesis.py",
        "run_application.py",
        "run_reasoning.py",
        "exam_contribution.py",
        "prepare_reasoning.py",
        "score_contribution.py",
        "reasoning_pairs.py",
        "live_results.py",
        "score_hybrid.py",
    ):
        files.extend((root / "tools").glob(pattern))
    return digest({str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest() for p in files})


def votes(jury, additional):
    updated = []
    for j in jury:
        key = j["search"]["claim"]
        if key not in additional:
            updated.append(j)
            continue
        item = additional[key]
        hits = [v["hit"] for v in j["votes"]]
        if hits.count(item["hit"]) != 1:
            raise ValueError("unmatched evidence")
        # Replace the earlier reading of this passage, never vote twice.
        updated.append(dict(j, votes=[item if v["hit"] == item["hit"] else v for v in j["votes"]]))
    return updated


def decide(layout, checks, raw, cal, relative):
    delta = [x["logits"][0] - x["logits"][1] for x in raw[1:]]
    return route(layout, checks, raw[0]["logits"], delta, cal, relative)


def question(search, extra, cal, row, r, old, jury, raw, updated, direct, screen):
    if digest(fusion(row, r, jury, raw, updated, direct, screen, cal)) != digest(old):
        raise ValueError("154 decision drift")
    layout = layout_for(row)
    paths, trace = apply(row, layout, r["checks"], jury, search)
    new = votes(jury, extra)
    checks = extend(r["checks"], paths)
    options = screen["options"]
    stripped = extend(generic(r["checks"], options), paths)
    g = decide(layout, stripped, raw, cal, r["relative"])
    original = r["decision"]["prompt"] == "original"
    outputs = raw if original else updated

    def with_checks(items):
        if original:
            items = [dict(c, source=o["original"]) for c, o in zip(items, options, strict=True)]
        result = decide(layout, items, outputs, cal, r["relative"])
        return dict(r, checks=items, limits=result["limits"], decision=result)

    aligned = with_checks(checks)
    initial = with_checks(r["checks"])
    if initial["decision"]["choice"] != r["decision"]["choice"]:
        raise ValueError("changed base selection")

    def choose(record, readings):
        return combine(layout, record, readings, outputs, direct["logits"], cal)

    panel = choose(aligned, new)
    before = old["arms"]
    arms = dict(
        stage154=before["integrated"],
        integrated=panel["choice"],
        generic154=before["generic"],
        generic=g["choice"],
        generic_rules=g["limits"]["rule_choice"],
        graph=choose(aligned, jury)["choice"],
        reread=choose(initial, new)["choice"],
        rules=aligned["limits"]["rule_choice"],
        direct=before["direct"],
        rag=before["rag"],
    )
    return dict(
        arms=arms,
        panel=panel,
        checks=checks,
        limits=aligned["limits"],
        generic=g,
        trace=trace,
        paths=paths,
    )


def replay(folder, base, old, out, year):
    prior.registered(year)
    b, control, search, jury, last = controls(folder, base, old, year)
    validate_batch(b)
    s = str(year % 100)
    trials = read(out / "trials-9b")
    if trials["config"]["name"] != "9b" or trials["config"]["threads"] != CONTROL["threads"]:
        raise ValueError("changed reference model")
    judged = generate(b, search, jury, fit(validate(trials)), previous=read(out / ("judged" + s)))
    extra = {r["claim"]: r for r in judged["records"]}
    if len(extra) != len(judged["records"]):
        raise ValueError("repeated reading")
    sources = dict(
        raw=read(base / ("raw" + s)),
        updated=read(base / ("updated" + s)),
        calibration=read(CALIBRATION),
        direct=read(folder / ("direct" + s)),
        screened=read(folder / ("screen" + s)),
    )
    if any(digest(v) != control[k] for k, v in sources.items()):
        raise ValueError("changed raw inputs")
    records = [
        question(search, extra, sources["calibration"]["fit"], *parts)
        for parts in zip(
            b["rows"],
            control["records"],
            last["records"],
            jury["records"],
            sources["raw"]["raw"],
            sources["updated"]["raw"],
            sources["direct"]["records"],
            sources["screened"]["records"],
            strict=True,
        )
    ]
    counts = Counter()
    for row in jury["records"]:
        for j in row:
            if item := extra.get(j["search"]["claim"]):
                previous = next(v for v in j["votes"] if v["hit"] == item["hit"])
                counts["prior_" + previous["view"]["outcome"]] += 1
                counts["current_" + item["view"]["outcome"]] += 1
                counts["tokens"] += item["raw"]["tokens"]
                counts["accepted"] += int(signal([item])[1] == "used")
    return dict(
        version=VERSION,
        year=year,
        batch=digest(b),
        day=control["day"],
        baseline=digest(last),
        calibration=control["calibration"],
        control=CONTROL,
        code=code(),
        records=records,
        stress=digest(read(out / "stress")),
        trials=digest(trials),
        selection=judged["selection"],
        reviewed=digest(judged),
        requests=len(extra),
        readings=counts,
    )


def freeze(report):
    rs = report["records"]
    if not rs or any(
        set(r["arms"]) != set(ARMS)
        or r["arms"]["integrated"] != r["panel"]["choice"]
        or r["arms"]["rules"] != r["limits"]["rule_choice"]
        for r in rs
    ):
        raise ValueError("invalid transfer arm")
    return {k: v for k, v in report.items() if k != "records"} | dict(
        result=digest(report),
        questions=len(rs),
        predictions={name: digest([r["arms"][name] for r in rs]) for name in ARMS},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("replay", "verify"))
    for name in ("folder", "base", "old", "out"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    for year in prior.YEARS:
        r = replay(a.folder, a.base, a.old, a.out, year)
        for name, value in (("experiment", r), ("freeze", freeze(r))):
            path = a.out / f"{name}{year%100}"
            if a.mode == "verify":
                if digest(read(path)) != digest(value):
                    raise ValueError("replay mismatch")
                print("verified", path.name, digest(value), flush=True)
            else:
                save(path, value)
