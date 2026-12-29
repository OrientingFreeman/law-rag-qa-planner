"""A one-shot test paper. Preparation never loads a key or a session response."""

import json
from pathlib import Path
from tools.transfer_exam import (
    MANIFEST,
    read,
    BASE,
    GRADE7,
    Exclusions,
    add_paper,
    check,
    units,
    digest,
)
from tools.run_transfer import save

SPEC = MANIFEST.with_name("exam_independent.json")


def assessed(row):
    # Narrative, count and paired classification items retain their option slots.
    if row[0].partition("?")[2].strip() and "ㄱ." not in row[0]:
        return row[1:]
    return units(row)


def prepare(folder, export, previous, development, regression):
    meta = json.loads(SPEC.read_text())
    rows = read(folder, "2025-military", meta["paper"])
    known = Exclusions(export)
    for name, entry in json.loads(GRADE7.read_text()).items():
        add_paper(known, read(previous, name, entry["pdf_digest"]))
    for name, entry in json.loads(BASE.read_text())["papers"].items():
        add_paper(known, read(development, name, entry["digest"]))
    add_paper(known, check(json.loads(regression.read_text()))["rows"])
    overlaps = [n for n, row in enumerate(rows, 1) if any(known.overlaps(x) for x in assessed(row))]
    return dict(year=2025, rows=rows, overlaps=overlaps)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "export", "previous", "development", "regression", "output"):
        p.add_argument(name, type=Path)
    args = vars(p.parse_args())
    output = args.pop("output")
    batch = prepare(**args)
    if digest(batch) != json.loads(SPEC.read_text())["batch"]:
        raise ValueError("changed split")
    save(output, batch)
