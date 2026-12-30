"""Recompute every new search and decision from pinned model outputs before grading."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from . import collect_readiness as collect
from .collect_readiness import prior, read, save, DATA, CONTROL, digest
from .run_synthesis import CALIBRATION
from law_rag.reasoning.exam_panel import combine, POLICY
from law_rag.reasoning.exam_independent import update
from law_rag.reasoning.exam_router import route
from law_rag.reasoning.exam_decisions import layout_for

ARMS = (
    "integrated",
    "stage148",
    "rules",
    "direct",
    "rag",
    "screened_rag",
    "law",
    "case",
    "no_direct",
    "generic",
    "generic_rules",
)
GENERIC = frozenset(
    (
        "whole_provision",
        "whole_predicate",
        "closed_mode",
        "full_scope",
        "aligned_scope",
        "located_whole_predicate",
        "located_equivalent",
        "quoted_statutory_definition",
        "guarded_scope",
    )
)
VERSION = "readiness.154"


def code_hash():
    root = Path(__file__).resolve().parents[1]
    sources = list((root / "law_rag/reasoning").glob("exam_*.py"))
    sources.extend((root / "tools").glob("*readiness.py"))
    sources.extend(
        root / "tools" / name
        for name in (
            "run_synthesis.py",
            "run_application.py",
            "run_reasoning.py",
            "exam_contribution.py",
            "score_contribution.py",
            "score_hybrid.py",
            "prepare_reasoning.py",
            "reasoning_pairs.py",
            "live_results.py",
        )
    )
    return digest({str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest() for p in sources})


def validate_batch(batch):
    prior.registered(batch["year"])
    if set(batch) != {"year", "rows", "overlaps"} or len(batch["rows"]) != 20:
        raise ValueError("invalid batch schema")
    for row in batch["rows"]:
        if len(row) != 5 or any(
            not isinstance(v, str)
            or not v.strip()
            or any(mark in v for mark in ("해설", "정답", "<|"))
            for v in row
        ):
            raise ValueError("unsafe input")


def generic(checks, options):
    # Do not carry over a prior verdict, feasibility set, or answer chosen by a bespoke rule.
    result = []
    for c, o in zip(checks, options, strict=True):
        if c["label"] != o["label"]:
            raise ValueError("option order")
        result.append(
            update(
                dict(
                    label=c["label"],
                    state="UNKNOWN",
                    source=o["original"],
                    proofs=[p for p in c["proofs"] if p["method"] in GENERIC],
                )
            )
        )
    return result


def fusion(row, r, jury, output, updated, plain, screened, fit):
    layout = layout_for(row)
    options = screened["options"]
    origin = [dict(c, source=o["original"]) for c, o in zip(r["checks"], options, strict=True)]
    original = r["decision"]["prompt"] == "original"
    aligned = dict(r, checks=origin) if original else r
    args = (layout, aligned, jury, output if original else updated, plain["logits"], fit)
    panel = combine(*args)
    stripped = generic(r["checks"], options)
    g = route(
        layout,
        stripped,
        output[0]["logits"],
        [o["logits"][0] - o["logits"][1] for o in output[1:]],
        fit,
        r["relative"],
    )
    arms = dict(
        r["arms"],
        stage148=r["arms"]["integrated"],
        integrated=panel["choice"],
        law=combine(*args, kind="law", use_direct=False)["choice"],
        case=combine(*args, kind="case", use_direct=False)["choice"],
        no_direct=combine(*args, use_direct=False)["choice"],
        generic=g["choice"],
        generic_rules=g["limits"]["rule_choice"],
    )
    return dict(arms={k: arms[k] for k in ARMS}, panel=panel, generic=g)


def replay(folder, baseline, out, year):
    prior.registered(year)
    b, day = prior.paper(folder, year)
    validate_batch(b)
    jury = collect.run(folder, baseline, out, year)
    s = str(year % 100)
    base = read(baseline / ("experiment" + s))
    config = read(CALIBRATION)
    raw = read(baseline / ("raw" + s))
    updated = read(baseline / ("updated" + s))
    direct = read(folder / ("direct" + s))
    screen = read(folder / ("screen" + s))
    for name, value in dict(
        raw=raw, updated=updated, direct=direct, screened=screen, calibration=config
    ).items():
        if digest(value) != base[name]:
            raise ValueError("different " + name)
    if digest(base) != jury["baseline"] or digest(b) != jury["batch"] or base["day"] != day:
        raise ValueError("different run")
    records = [
        fusion(*parts, config["fit"])
        for parts in zip(
            b["rows"],
            base["records"],
            jury["records"],
            raw["raw"],
            updated["raw"],
            direct["records"],
            screen["records"],
            strict=True,
        )
    ]
    claims = [c for items in jury["records"] for c in items]
    votes = [v["raw"] for c in claims for v in c["votes"]]
    unique = {v["prompt"]: v for v in votes}
    if any(unique[v["prompt"]] != v for v in votes):
        raise ValueError("inconsistent repeated prompt")
    search = Counter()
    for c in claims:
        search["claims"] += 1
        search["read"] += bool(c["votes"])
        search["ranked"] += bool(c["search"]["ranking"])
        search.update(c["search"]["selected"].keys())
    return dict(
        version=VERSION,
        year=year,
        day=day,
        batch=digest(b),
        baseline=digest(base),
        control=CONTROL,
        calibration=digest(config),
        jury=digest(jury),
        policy=POLICY,
        code=code_hash(),
        stress=digest(read(out / "stress")),
        search=search,
        requests=len(votes),
        unique=len(unique),
        tokens=sum(v["tokens"] for v in unique.values()),
        records=records,
    )


def freeze(report):
    records = report["records"]
    if not records or any(
        set(r["arms"]) != set(ARMS) or r["arms"]["integrated"] != r["panel"]["choice"]
        for r in records
    ):
        raise ValueError("invalid decision log")
    return {k: v for k, v in report.items() if k != "records"} | dict(
        result=digest(report),
        questions=len(records),
        predictions={k: digest([r["arms"][k] for r in records]) for k in ARMS},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("replay", "verify"))
    for name in ("folder", "baseline", "out"):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    for y in prior.YEARS:
        result = replay(a.folder, a.baseline, a.out, y)
        for name, value in (("experiment", result), ("freeze", freeze(result))):
            path = a.out / f"{name}{y%100}"
            if a.mode == "verify":
                if digest(read(path)) != digest(value):
                    raise ValueError("replay mismatch")
                print("verified", path.name, digest(value), flush=True)
            else:
                save(path, value)
