"""Build the blind grade-nine batch without reading the key or dropping questions."""

import argparse
import json
import re
from pathlib import Path
from tools.exam_independent import (
    SPEC,
    Exclusions,
    GRADE7,
    BASE,
    add_paper,
    read,
    check,
    assessed,
    digest,
    save,
)

LIVE = SPEC.with_name("exam_live.json")


def normalize(row):
    head = re.sub(r"\?\s*\(다툼이 있으면 판\s*례에 의함\)", "?", row[0])
    return [head.strip(), *row[1:]]


def prepare(folder, export, previous, development, regression, calibration):
    spec = json.loads(LIVE.read_text())
    rows = [normalize(r) for r in read(folder, "2025-nine", spec["paper"])]
    known = Exclusions(export)
    for name, entry in json.loads(GRADE7.read_text()).items():
        add_paper(known, read(previous, name, entry["pdf_digest"]))
    for name, entry in json.loads(BASE.read_text())["papers"].items():
        add_paper(known, read(development, name, entry["digest"]))
    add_paper(known, check(json.loads(regression.read_text()))["rows"])
    prior = json.loads(calibration.read_text())
    if digest(prior) != json.loads(SPEC.read_text())["batch"]:
        raise ValueError("wrong calibration set")
    add_paper(known, prior["rows"])
    overlaps = [i for i, r in enumerate(rows, 1) if any(known.overlaps(x) for x in assessed(r))]
    return dict(year=2025, rows=rows, overlaps=overlaps)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in (
        "folder",
        "export",
        "previous",
        "development",
        "regression",
        "calibration",
        "output",
    ):
        p.add_argument(arg, type=Path)
    args = vars(p.parse_args())
    output = args.pop("output")
    result = prepare(**args)
    if digest(result) != json.loads(LIVE.read_text())["batch"]:
        raise ValueError("unexpected paper split")
    save(output, result)
