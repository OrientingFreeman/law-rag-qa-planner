"""Collect only new prompts for two open development exams, no grading files."""

from pathlib import Path
import argparse
from . import run_synthesis as old
from .run_synthesis import prior, DATA, read, digest, save
from law_rag.reasoning.exam_balanced_search import BalancedSearch
from law_rag.reasoning.exam_juror import plan, reading
from law_rag.reasoning.exam_live import LocalModel, WEIGHTS
from tools.run_reasoning import Checkpoints, CONTROL
from law_rag.reasoning.exam_opinion_links import PIN


def inputs(d, baseline, year):
    prior.registered(year)
    base = read(baseline / f"experiment{year%100}")
    lock = read(DATA / f"exam_synthesis_lock_{year}.json")
    if (
        old.freeze(base) != lock
        or base["year"] != year
        or base["control"] != CONTROL
        or base["original_sources"] != PIN
    ):
        raise ValueError("unexpected 148 control")
    b, system, _ = old.construct(d, baseline, year)
    if digest(b) != base["batch"] or system.describe() != base["inventory"]:
        raise ValueError("changed evidence")
    search = BalancedSearch(system.index, system.graph, system.links.warnings)
    return b, base, search


def run(folder, baseline, out, year, model=None):
    b, base, search = inputs(folder, baseline, year)
    path = out / f"jury{year%100}"
    prior_rows = iter(read(path)["records"]) if model is None else None
    records = []
    for i, claims in enumerate(plan(search, b, base), 1):
        frozen = iter(next(prior_rows)) if prior_rows is not None else None
        row = []
        for report, jobs in claims:
            stored = iter(next(frozen)["votes"]) if frozen is not None else None
            votes = []
            for hit, text in jobs:
                r = model.infer(text) if model is not None else next(stored)["raw"]
                votes.append(dict(hit=hit, raw=r, view=reading(r, text)))
            row.append(dict(search=report, votes=votes))
        records.append(row)
        if model:
            print(year, i, sum(len(c["votes"]) for c in row), flush=True)
    report = dict(batch=digest(b), baseline=digest(base), control=CONTROL, records=records)
    if model and not path.exists():
        save(path, report)
    elif report != read(path):
        raise ValueError("different sources or scores")
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["infer", "verify"])
    for k in ("folder", "baseline", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    model = None
    if a.mode == "infer":
        model = Checkpoints(
            LocalModel(a.folder / WEIGHTS, CONTROL["threads"]),
            a.out / "ck",
            dict(CONTROL, role="evidence.150"),
        )
    for y in prior.YEARS:
        r = run(a.folder, a.baseline, a.out, y, model)
        print(y, digest(r), flush=True)


if __name__ == "__main__":
    main()
