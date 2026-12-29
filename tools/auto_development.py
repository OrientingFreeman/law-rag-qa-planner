"""Repeat the original 46-question development split without consulting keys."""

import argparse
import json
from pathlib import Path

from tools.auto_exam import Engine, prepare, predict, load, load_cases, save
from tools.exam_independent import BASE, Exclusions, assessed, read


def development(folder, export):
    known = Exclusions(export)
    for name, entry in json.loads(BASE.read_text())["papers"].items():
        rows = read(folder, name, entry["digest"])
        ids = [i for i, r in enumerate(rows, 1) if not any(known.overlaps(c) for c in assessed(r))]
        yield name, ids, dict(year=int(name[:4]), rows=[rows[i - 1] for i in ids])


def replay(folder, export, bank, cases, extra):
    docs = load(bank)
    index = load_cases(cases)
    more = load_cases(extra, supplement=True)
    output = {}
    for name, ids, batch in development(folder, export):
        # Conservative spring cutoff shared by the development cohorts.
        day = str(batch["year"]) + "-04-01"
        prior = prepare(batch, docs, index, more, day)
        result = predict(batch, prior, Engine(docs | index | more, day))
        output[name] = dict(ids=ids, **result)
    if sum(len(r["records"]) for r in output.values()) != 46:
        raise ValueError("development drift")
    return output


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("folder", "export", "bank", "cases", "extra", "output"):
        p.add_argument(k, type=Path)
    args = vars(p.parse_args())
    out = args.pop("output")
    save(out, replay(**args))
