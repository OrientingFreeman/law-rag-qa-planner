"""New local readings on well-scoped unresolved evidence. No answer files."""

from pathlib import Path
import argparse
from .collect_readiness import (
    inputs,
    prior,
    read,
    save,
    digest,
    DATA,
    CONTROL,
    LocalModel,
    Checkpoints,
    WEIGHTS,
)
from law_rag.reasoning.exam_staged_review import select, request, measure, review
from law_rag.reasoning.exam_trial_metrics import fit, validate
from law_rag.reasoning.exam_decisions import layout_for
from law_rag.reasoning.exam_generalization import remove_heading


def controls(folder, baseline, old, year):
    prior.registered(year)
    b, base, search = inputs(folder, baseline, year)
    lock = read(DATA / f"exam_readiness_lock_{year}.json")
    jury = read(old / f"jury{year%100}")
    experiment = read(old / f"experiment{year%100}")
    if (
        digest(jury) != lock["jury"]
        or digest(experiment) != lock["result"]
        or digest(base) != lock["baseline"]
        or digest(b) != lock["batch"]
        or jury["baseline"] != digest(base)
        or jury["control"] != CONTROL
    ):
        raise ValueError("154 baseline mismatch")
    return b, base, search, jury, experiment


def generate(batch, search, jury, config, model=None, previous=None):
    records = []
    for row, js in zip(batch["rows"], jury["records"], strict=True):
        layout = layout_for(row)
        for j, t, label in zip(js, layout.claims, layout.labels, strict=True):
            key = j["search"]["claim"]
            if digest([row[0], label, t]) != key:
                raise ValueError("claim mismatch")
            hit = select(j)
            if hit is None:
                continue
            claim = remove_heading(t, layout)
            source = search.resolve(hit)
            trace = review(claim, source, hit, search.index.day)
            prompt = request(claim, source, config)
            raw = model.infer(prompt) if model else previous["records"][len(records)]["raw"]
            records.append(
                dict(claim=key, trace=trace, hit=hit, view=measure(raw, prompt, config), raw=raw)
            )
            if model:
                print(batch["year"], len(records), raw["tokens"], flush=True)
    result = dict(
        selection=config, control=CONTROL, jury=digest(jury), batch=digest(batch), records=records
    )
    if previous is not None and digest(previous) != digest(result):
        raise ValueError("different staged judgment")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "baseline", "old", "out"):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    config = fit(validate(read(a.out / "trials-9b")))
    backend = Checkpoints(
        LocalModel(a.folder / WEIGHTS, CONTROL["threads"]),
        a.out / "ck",
        dict(CONTROL, role="stage156"),
    )
    for y in prior.YEARS:
        b, _, search, jury, _ = controls(a.folder, a.baseline, a.old, y)
        path = a.out / f"judged{y%100}"
        r = generate(b, search, jury, config, backend, read(path) if path.exists() else None)
        if not path.exists():
            save(path, r)
