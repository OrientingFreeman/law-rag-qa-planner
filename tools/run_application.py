"""Collect new paired inference and freeze all stage 131 arms before scoring."""

import argparse
from pathlib import Path

from law_rag.reasoning.exam_analogies import SOURCE_PIN
from law_rag.reasoning.exam_asof import AsOf, versions
from law_rag.reasoning.exam_application import Application, paired_route
from tools.exam_contribution import (
    CALIBRATION,
    CONTROL,
    DATA,
    Checkpoints,
    LocalModel,
    WEIGHTS,
    combine,
    corpus,
    digest,
    infer,
    paper,
    read,
    save,
)
from tools.exam_contribution import freeze as prior_freeze

YEARS = (2019, 2020)
EXTRA = ("stage123", "rules123", "unguarded", "without_holdings", "rules_without_holdings")


def registered(year):
    if year not in YEARS:
        raise ValueError("development batches only")
    return read(DATA / f"exam_contribution_lock_{year}.json")


def inputs(folder, year):
    reg = registered(year)
    batch, day = paper(folder, year)
    engine = corpus(folder, day)

    def pinned(name, field):
        data = read(folder / f"{name}{year%100}")
        if digest(data) != reg[field]:
            raise ValueError("different input " + name)
        return data

    return batch, engine, pinned("audit", "audit"), pinned("screen", "screened")


def collect(folder, out):
    ck = out / "ck"
    ck.mkdir(parents=True, exist_ok=False)
    model = Checkpoints(LocalModel(folder / WEIGHTS, CONTROL["threads"]), ck, CONTROL)
    for year in YEARS:
        b, e, a, s = inputs(folder, year)
        for tag, info in (("updated", s), ("raw", a)):
            save(out / f"{tag}{year%100}", infer(model, b, e, info))


def inference_counts(*runs):
    unique = {}
    calls = 0
    for run in runs:
        for row in run["raw"]:
            for response in row:
                calls += 1
                key = response["prompt"]
                if unique.setdefault(key, response) != response:
                    raise ValueError("different model response for shared input")
    return dict(
        requests=calls, unique=len(unique), tokens=sum(r["tokens"] for r in unique.values())
    )


def replay(folder, out, year):
    batch, engine, audit, screened = inputs(folder, year)
    short = str(year % 100)
    raw, updated = (read(out / (name + short)) for name in ("raw", "updated"))
    direct, proofs = (read(folder / (name + short)) for name in ("direct", "proof"))
    baseline = combine(batch, engine, audit, direct, raw, screened, updated, proofs)
    reg = registered(year)
    if any(
        baseline[k] != reg[k]
        for k in ("day", "batch", "calibration", "proofs", "direct", "control")
    ):
        raise ValueError("changed controls")
    app = Application(AsOf(engine, versions(folder)))
    fit = read(CALIBRATION)["fit"]
    rows = []
    for row, s, r, u, old in zip(
        batch["rows"],
        screened["records"],
        raw["raw"],
        updated["raw"],
        baseline["records"],
        strict=True,
    ):
        check = app.analyse(row, s)
        limited = app.analyse(row, s, include_holdings=False)
        decision, always = paired_route(row, check, s, r, u, fit, app.asof.units)
        restricted, _ = paired_route(row, limited, s, r, u, fit, app.asof.units)
        prior = old["arms"]
        arms = dict(
            prior,
            stage123=prior["integrated"],
            rules123=prior["rules"],
            unguarded=always["choice"],
            without_holdings=restricted["choice"],
            rules_without_holdings=limited["choice"],
            integrated=decision["choice"],
            rules=check["choice"],
        )
        rows.append(
            dict(
                check,
                arms=arms,
                decision=decision,
                unguarded=always,
                without_holdings=restricted,
                states123=[c["state"] for c in old["checks"]],
            )
        )
    return dict(
        baseline,
        records=rows,
        policy="application.131",
        inference=inference_counts(raw, updated),
        registry=SOURCE_PIN,
        replay123=digest(baseline),
        identical123=prior_freeze(baseline) == reg,
    )


def freeze(report):
    base = prior_freeze(report)
    base["predictions"].update(
        {name: digest([r["arms"][name] for r in report["records"]]) for name in EXTRA}
    )
    return base


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("infer", "replay", "verify"))
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    if args.mode == "infer":
        return collect(args.folder, args.out)
    for year in YEARS:
        result = replay(args.folder, args.out, year)
        for tag, data in (("experiment", result), ("freeze", freeze(result))):
            dest = args.out / f"{tag}{year%100}"
            if args.mode == "verify":
                if digest(read(dest)) != digest(data):
                    raise ValueError("failed replay " + tag)
                print("verified", dest.name, digest(data))
            else:
                save(dest, data)


if __name__ == "__main__":
    main()
