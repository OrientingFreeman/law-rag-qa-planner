"""Recompute the 131 control and apply 132–140 without access to answer keys."""

from collections import Counter
from pathlib import Path
import argparse
from tools import run_application as prior
from tools.exam_contribution import ARMS, CALIBRATION, DATA, read, save
from tools.probe_generalization import exercise
from law_rag.reasoning.exam_application import Application, paired_route
from law_rag.reasoning.exam_asof import AsOf, versions
from law_rag.reasoning.exam_generalization import Generalization, restrict
from law_rag.reasoning.exam_scope_review import PIN
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.exam_decisions import layout_for
from law_rag.reasoning.exam_mutations import summarize

EXTRA = (
    "stage123",
    "stage131",
    "rules131",
    "without_review",
    "without_review_rules",
    "without_chains",
    "without_chains_rules",
)
POLICY = "generalization.140"


def replay(folder, out, year):
    # Only the answer-free control replay is reused. All model responses in
    # both retrieval arms must belong to the newly collected run.
    prior.registered(year)
    control = prior.replay(folder, out, year)
    lock = read(DATA / f"exam_application_lock_{year}.json")
    batch, e, _, screened = prior.inputs(folder, year)
    a = AsOf(e, versions(folder))
    system = Generalization(a)
    original = Application(a)
    raw, updated = (read(out / f"{prefix}{year%100}")["raw"] for prefix in ("raw", "updated"))
    counts = dict(prior=Counter(), added=Counter())
    fit = read(CALIBRATION)["fit"]
    records = []
    for row, record, s, r, u in zip(
        batch["rows"], control["records"], screened["records"], raw, updated, strict=True
    ):
        layout = layout_for(row)
        base = original.analyse(row, s)
        if digest(base["checks"]) != digest(record["checks"]):
            raise ValueError("control drift")
        enhanced = system.analyse(row, base)
        tests = exercise(original, system, row, s, base, enhanced)
        for name in counts:
            counts[name].update(tests[name])
        old = record["arms"]
        votes = {name: old[name] for name in ARMS}
        votes.update(stage123=old["stage123"], stage131=old["integrated"], rules131=old["rules"])
        decisions = {}
        for tag, candidate in (
            ("integrated", enhanced),
            ("without_review", restrict(layout, enhanced, registry=True)),
            ("without_chains", restrict(layout, enhanced, chains=True)),
        ):
            decision, _ = paired_route(row, candidate, s, r, u, fit, a.units)
            decisions[tag] = decision
            votes[tag] = decision["choice"]
            votes["rules" if tag == "integrated" else tag + "_rules"] = candidate["choice"]
        records.append(
            dict(
                enhanced,
                arms=votes,
                decision=decisions["integrated"],
                decisions=decisions,
                states131=[c["state"] for c in base["checks"]],
            )
        )
    return dict(
        control,
        policy=POLICY,
        scope_registry=PIN,
        baseline131=digest(control),
        identical131=prior.freeze(control) == lock,
        records=records,
        mutations={name: summarize(v) for name, v in counts.items()},
    )


def freeze(report):
    if not report["records"]:
        raise ValueError("empty run")
    return {k: v for k, v in report.items() if k not in ("records", "mutations")} | dict(
        result=digest(report),
        questions=len(report["records"]),
        mutations=digest(report["mutations"]),
        predictions={
            arm: digest([r["arms"][arm] for r in report["records"]]) for arm in ARMS + EXTRA
        },
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("infer", "replay", "verify"))
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    if args.mode == "infer":
        return prior.collect(args.folder, args.out)
    for year in prior.YEARS:
        report = replay(args.folder, args.out, year)
        for name, value in (("experiment", report), ("freeze", freeze(report))):
            path = args.out / f"{name}{year%100}"
            if args.mode == "verify":
                if digest(read(path)) != digest(value):
                    raise ValueError("changed output " + name)
                print("verified", path.name, digest(value), flush=True)
            else:
                save(path, value)


if __name__ == "__main__":
    main()
