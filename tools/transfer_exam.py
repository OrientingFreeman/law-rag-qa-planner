"""Prepare a project-unseen procedure paper. This process never opens the scoring key."""

import argparse
import json
from pathlib import Path
import re
import subprocess
from hashlib import sha256

from law_rag.reasoning.exam_evaluation import digest
from tools.check_exam_coverage import Exclusions, add_paper, read, BASE, GRADE7

PAPER = "e386dbd9f257e8741741f59f12d76df20ac21aeb81cca9851c161676f53722fe"
MANIFEST = Path(__file__).resolve().parents[1] / "evaluation/datasets/exam_transfer.json"


def layout(path, checksum):
    if sha256(path.read_bytes()).hexdigest() != checksum:
        raise ValueError("unrecognized PDF")
    return subprocess.check_output(["pdftotext", "-layout", str(path.resolve()), "-"]).decode()


def extract(text, size):
    text = "\n".join(x.strip() for x in text.splitlines())
    start = 0
    rows = []
    for i, m in enumerate(re.finditer(r"(?m)정답[^\n]*$", text), 1):
        section = text[start : m.start()]
        start = m.end()
        headers = list(re.finditer(r"(?m)^" + str(i) + r"\.\s+", section))
        if not headers:
            raise ValueError("missing header")
        body = section[headers[-1].end() :].strip()
        if (
            body.count("?") != 1
            or re.findall("[①-⑳]", body) != list("①②③④")
            or re.search("정답|해설|정오|[○×]", body)
        ):
            raise ValueError("ambiguous item")
        row = [" ".join(x.split()) for x in re.split("[①-④]", body)]
        row[0] = re.sub(r"(?<=\?)\s*\(다툼이 있는 경우 [판관]례에 의\s*함\)", "", row[0]).strip()
        if not all(row) or "?" not in row[0]:
            raise ValueError("empty option")
        rows.append(row)
    if len(rows) != size or len(set(map(tuple, rows))) != size:
        raise ValueError("incomplete paper")
    return rows


def units(row):
    head, *choices = row
    stem, sep, passage = head.partition("?")
    if (
        not sep
        or not stem.strip()
        or "?" in passage
        or len(choices) not in (4, 5)
        or not all(c.strip() for c in choices)
    ):
        raise ValueError("invalid question")
    if not passage.strip():
        return choices
    parts = re.split(r"([ㄱ-ㅎ])\.", passage)
    labels = parts[1::2]
    statements = [p.strip() for p in parts[2::2]]
    if (
        parts[0].strip()
        or not labels
        or list("ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ"[: len(labels)]) != labels
        or not all(statements)
    ):
        raise ValueError("unsupported passage")
    return statements


def split(paper, export, previous, development):
    rows = extract(layout(paper, PAPER), 25)
    exclusions = Exclusions(export)
    for name, d in json.loads(GRADE7.read_text()).items():
        add_paper(exclusions, read(previous, name, d["pdf_digest"]))
    for name, d in json.loads(BASE.read_text())["papers"].items():
        add_paper(exclusions, read(development, name, d["digest"]))
    overlaps = [
        i for i, row in enumerate(rows, 1) if any(exclusions.overlaps(s) for s in units(row))
    ]
    return dict(year=2024, rows=rows, overlaps=overlaps)


def check(batch):
    if digest(batch) != json.loads(MANIFEST.read_text())["batch"]:
        raise ValueError("paper or overlap split changed")
    return batch


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("paper", "export", "previous", "development", "output"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    data = check(split(a.paper, a.export, a.previous, a.development))
    with a.output.open("x") as f:
        json.dump(data, f, ensure_ascii=False)
    print(digest(data))
