"""Replay locally supplied grade 7 question papers against an answer-free baseline."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from .exam_holdout import Exclusions, parse_paper
from .evaluate_choices import probe
from law_rag.reasoning.exam_search import local_index

BASELINE = Path(__file__).resolve().parents[1] / "evaluation/datasets/exam_holdout_baseline.json"


def check(directory, export, model_dir=None):
    data = json.loads(BASELINE.read_text(encoding="utf-8"))
    excluded = Exclusions(export)
    search = local_index(model_dir)
    for year, record in data.items():
        path = directory / (year + ".pdf")
        if sha256(path.read_bytes()).hexdigest() != record["pdf_digest"]:
            raise ValueError(f"{year} source differs from {record['source']}")
        text = subprocess.check_output(["pdftotext", "-raw", str(path.resolve()), "-"]).decode(
            "utf-8"
        )
        result = probe(
            parse_paper(text, int(year)), int(year), exclusions=excluded, retriever=search
        )
        expected = record["sparse"]
        if result["cohort_digest"] != expected["cohort_digest"]:
            raise ValueError(f"{year} paper extraction changed")
        if model_dir is not None:
            expected = dict(
                expected, backend="hybrid", suggested_only=record["hybrid_suggested_only"]
            )
        if result != expected:
            raise ValueError(f"{year} probe changed: {result}")
        print(
            year,
            record["partition"],
            "proposed/units",
            result["proposed"],
            result["units"],
            "answered/questions",
            result["answered"],
            result["questions"],
        )
    print("PASS grade 7 coverage")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("papers", type=Path)
    cli.add_argument("export", type=Path)
    cli.add_argument("--model-dir", type=Path)
    args = cli.parse_args()
    check(args.papers, args.export, args.model_dir)
