"""Extract only stem and option text from the archived 2020 grade-seven paper."""

import argparse
import json
import re
from pathlib import Path
from tools.live_paper import GRADE7, BASE, SPEC, Exclusions, add_paper, read, digest, save
from html import unescape
from hashlib import sha256
from tools.live_exam import inputs

PAGE = "79429de9e79a85e50866ecaa48d83455dd6e4e4e3968b208d85cb07a990eb5f2"
BATCH = "37e34661e8253221b1a583087b804111670f768365afbd3649b293b382069cb8"
DAY = "2020-09-26"


def plain(s):
    return " ".join(unescape(re.sub("<[^>]*>", " ", s)).split())


def questions(page):
    if sha256(page).hexdigest() != PAGE:
        raise ValueError("unrecognized paper")
    rows = []
    for i, (n, stem, choices) in enumerate(
        re.findall(
            r'<section class="card" id="q(\d+)">\s*<h2>[^<]*</h2>\s*<div class="qt">(.*?)</div>\s*<ol class="qc">(.*?)</ol>',
            page.decode(),
            re.S,
        ),
        1,
    ):
        options = re.findall(r'<span class="m">([①-④])</span><span>(.*?)</span>', choices, re.S)
        if int(n) != i or "".join(m for m, _ in options) != "①②③④":
            raise ValueError("invalid numbering")
        row = [plain(stem), *[plain(x) for _, x in options]]
        if len(set(row)) != 5 or re.search("정답|해설|<[^>]+>", " ".join(row)):
            raise ValueError("ambiguous content")
        rows.append(row)
    if len(rows) != 20:
        raise ValueError("incomplete paper")
    return rows


def prepare97(page, export, previous, development, regression, calibration, nine):
    rows = questions(page.read_bytes())
    known = Exclusions(export)
    for name, entry in json.loads(GRADE7.read_text()).items():
        add_paper(known, read(previous, name, entry["pdf_digest"]))
    for name, entry in json.loads(BASE.read_text())["papers"].items():
        add_paper(known, read(development, name, entry["digest"]))
    for file, spec in (
        (regression, "exam_transfer.json"),
        (calibration, "exam_independent.json"),
        (nine, "exam_live.json"),
    ):
        b = json.loads(file.read_text())
        if digest(b) != json.loads(SPEC.with_name(spec).read_text())["batch"]:
            raise ValueError("wrong prior batch")
        add_paper(known, b["rows"])
    overlaps = [
        i
        for i, r in enumerate(rows, 1)
        if any(known.overlaps(x) for x in (re.split("[ㄱ-ㅎ]\\.", r[0])[1:] or r[1:]))
    ]
    batch = dict(rows=rows, year=2020, overlaps=overlaps)
    inputs(batch)
    if digest(batch) != BATCH:
        raise ValueError("paper or development overlap changed")
    return batch


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in (
        "page",
        "export",
        "previous",
        "development",
        "regression",
        "calibration",
        "nine",
        "output",
    ):
        p.add_argument(arg, type=Path)
    args = vars(p.parse_args())
    output = args.pop("output")
    save(output, prepare97(**args))
