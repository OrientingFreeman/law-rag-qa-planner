"""Pin answer-free batches and identify near duplicates without opening a scoring key."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import json
from tools.exam_holdout import Exclusions
from tools.prepare_grade7 import plain, BATCH, PAGE
from tools.live_exam import inputs, digest, save
from law_rag.reasoning.exam_composite import split

DATA = Path(__file__).resolve().parents[1] / "evaluation" / "datasets"
SPLIT = DATA / "exam_reasoning_split.json"
DAYS = {2017: "2017-08-26", 2018: "2018-08-18", 2019: "2019-08-17", 2020: "2020-09-26"}


def extract(page, count, *, controls=False):
    rows = []
    cards = re.findall(
        r'<section class="card" id="q(\d+)">\s*<h2>[^<]*</h2>\s*<div class="qt">(.*?)</div>\s*<ol class="qc">(.*?)</ol>',
        page.decode(),
        re.S,
    )
    for i, (n, stem, choices) in enumerate(cards, 1):
        items = re.findall(r'<span class="m">([①-④])</span><span>(.*?)</span>', choices, re.S)
        if (not controls and int(n) != i) or "".join(x for x, _ in items) != "①②③④":
            raise ValueError("broken question boundary")
        row = [plain(stem), *[plain(x) for _, x in items]]
        if len(set(row)) != 5 or re.search("정답|해설|<(?!(?:보기|사례)>)[^>]+>", " ".join(row)):
            raise ValueError("ambiguous text")
        rows.append(row)
    if len(rows) != count or len(set(map(tuple, rows))) != count:
        raise ValueError("partial or duplicated paper")
    return rows


def claims(rows):
    for row in rows:
        yield from split(row).claims


def prepare(folder, out):
    manifest = {"controls": {}, "papers": {}}
    known = Exclusions.from_claims([])

    def load(name, count):
        raw = (folder / (name + ".html")).read_bytes()
        manifest["controls"][name] = sha256(raw).hexdigest()
        return extract(raw, count, controls=name.startswith("n"))

    names = (
        [(str(y), 25) for y in range(2021, 2027)]
        + [(f"n{y}0", {2022: 16, 2024: 19}.get(y, 20)) for y in range(2014, 2027)]
        + [(f"n{y}1", 20) for y in range(2023, 2027)]
    )
    for name, n in names:
        for text in claims(load(name, n)):
            known.add(text)
    batches = {}
    for year in (2016, 2020, 2019, 2018, 2017):
        rows = load(str(year), 20)
        overlaps = [
            i for i, row in enumerate(rows, 1) if any(known.overlaps(t) for t in claims([row]))
        ]
        if year == 2020:
            overlaps = [7, 8, 14]  # retain the registered stage 97 cohort
        batch = dict(rows=rows, year=year, overlaps=overlaps)
        inputs(batch)
        if year == 2020 and (digest(batch) != BATCH or manifest["controls"]["2020"] != PAGE):
            raise ValueError("regression paper mismatch")
        manifest["papers"][str(year)] = dict(
            batch=digest(batch),
            overlaps=overlaps,
            day=DAYS.get(year),
            questions=len(rows),
            role={2016: "calibration", 2020: "regression", 2019: "transfer"}.get(year, "reserved"),
        )
        batches[year] = batch
        for t in claims(rows):
            known.add(t)
    if SPLIT.exists() and manifest != json.loads(SPLIT.read_text()):
        raise ValueError("input collection changed")
    out.mkdir(parents=True, exist_ok=True)
    for year, b in batches.items():
        save(out / str(year), b)
    save(out / "manifest", manifest)


def validate(batch):
    info = json.loads(SPLIT.read_text())["papers"][str(batch["year"])]
    if digest(batch) != info["batch"] or info["role"] not in ("regression", "transfer"):
        raise ValueError("invalid or reserved batch")
    return info["day"]


def download(folder):
    from urllib.parse import quote
    from tools.prepare_discovery import fetch

    for key, checksum in json.loads(SPLIT.read_text())["controls"].items():
        if key.startswith("n"):
            grade, year, subject = (
                9,
                key[1:5],
                "형사소송법개론" if key.endswith("1") else "형사소송법",
            )
        else:
            grade, year, subject = 7, key, "형사소송법"
        url = f"https://alltests.ai.kr/gong{grade}/" + quote(f"{year}-국가직-{grade}급-{subject}/")
        fetch([url] * 2, folder / (key + ".html"), checksum=checksum)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--download", action="store_true", help="Acquire only the pinned source pages")
    args = p.parse_args()
    if args.download:
        download(args.folder)
    prepare(args.folder, args.output)
