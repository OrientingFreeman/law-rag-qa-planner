"""Collect a new independent opinion only where a whole eligible passage can be supplied."""

import argparse
from pathlib import Path
from .collect_stages import (
    controls,
    prior,
    DATA,
    read,
    save,
    digest,
    LocalModel,
    Checkpoints,
    CONTROL,
    WEIGHTS,
)
from .run_transfer162 import freeze
from law_rag.reasoning.exam_authority_catalog import AuthorityGraph, candidate, History, truth
from law_rag.reasoning.exam_staged_review import request, measure
from law_rag.reasoning.exam_generalization import remove_heading
from law_rag.reasoning.exam_decisions import layout_for
from law_rag.reasoning.exam_application import common
from law_rag.reasoning.exam_all_claims import diagnose


def load(folder, baseline, old, last, out, year, books=()):
    prior.registered(year)
    batch, base, search, jury, _ = controls(folder, baseline, old, year)
    control = read(last / f"experiment{year%100}")
    lock = read(DATA / f"exam_transfer162_lock_{year}.json")
    if freeze(control) != lock or control["batch"] != digest(batch) or control["year"] != year:
        raise ValueError("162 baseline drift")
    catalog = read(out / "catalog")
    if digest(catalog) != "3f4c55de49c79f6673aafa2b09253aef77e7ee89c0df42c81f103f175837682a":
        raise ValueError("catalog mismatch")
    return batch, base, control, jury, AuthorityGraph(search, catalog, books)


def gather(batch, base, control, jury, graph, model=None, previous=None):
    config = control["selection"]
    results = []
    requests = 0
    for i, (row, r, js) in enumerate(
        zip(batch["rows"], control["records"], jury["records"], strict=True)
    ):
        layout = layout_for(row)
        history = History(common(row[0]))
        records = []
        for n, (text, label, check, j) in enumerate(
            zip(layout.claims, layout.labels, r["checks"], js, strict=True)
        ):
            if (
                digest([row[0], label, text]) != check["claim"]
                or check["claim"] != j["search"]["claim"]
            ):
                raise ValueError("changed proposition")
            claim = remove_heading(text, layout)
            context = not layout.patterns or base["records"][i]["relative"]
            report = graph.evaluate(claim, row[0], j["search"], history, context)
            diag = diagnose(check, j["search"], report["ranking"], context or bool(common(row[0])))
            vote = None
            h = candidate(report)
            if (
                h
                and truth(check) is None
                and not report["paths"]
                and not context
                and not common(row[0])
            ):
                source = graph.units[h["id"]].text
                prompt = request(claim, source, config)
                raw = model.infer(prompt) if model else previous["records"][i][n]["vote"]["raw"]
                vote = dict(
                    id=h["id"], raw=raw, view=measure(raw, prompt, config), source=digest(source)
                )
                requests += 1
            records.append(dict(audit=diag, report=report, vote=vote))
        results.append(records)
        if model:
            print(batch["year"], i + 1, requests, flush=True)
    result = dict(
        records=results,
        inventory=graph.describe(),
        control=digest(control),
        model=CONTROL,
        requests=requests,
    )
    if previous is not None and digest(result) != digest(previous):
        raise ValueError("different ranking, trace or reading")
    return result


def arguments(parser):
    for name in ("folder", "baseline", "old", "last", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument(
        "--commentary", nargs=3, action="append", metavar=("PRIVATE_JSON", "ISSUED", "KIND")
    )
    return parser.parse_args()


def setup(a, y):
    return load(
        a.folder,
        a.baseline,
        a.old,
        a.last,
        a.out,
        y,
        [(read(Path(f)), d, k) for f, d, k in a.commentary or []],
    )


if __name__ == "__main__":
    a = arguments(argparse.ArgumentParser(description=__doc__))
    engine = Checkpoints(
        LocalModel(a.folder / WEIGHTS, CONTROL["threads"]),
        a.out / "ck",
        dict(CONTROL, role="authority.170"),
    )
    for y in prior.YEARS:
        path = a.out / f"readings{y%100}"
        result = gather(*setup(a, y), model=engine, previous=read(path) if path.exists() else None)
        if not path.exists():
            save(path, result)
