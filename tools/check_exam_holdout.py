"""Replay locally supplied grade 7 question papers against an answer-free baseline."""

import argparse
from hashlib import sha256
import json
import re
from pathlib import Path
import subprocess

from .exam_holdout import Exclusions, parse_paper
from .evaluate_choices import probe
from law_rag.reasoning.exam_nli_model import KoreanNLI, MODEL, REVISION
from law_rag.reasoning.exam_nli_audit import audit
from law_rag.reasoning.exam_search import local_index

BASELINE = Path(__file__).resolve().parents[1] / "evaluation/datasets/exam_holdout_baseline.json"


def compare_booklet(text, choices):
    """Match the single known subject and form, retaining original question numbers."""
    matches = [
        line.split()[3:]
        for line in text.splitlines()
        if re.match(r"^\s*\d+\s+형사소송법\s+나\s", line)
    ]
    if len(matches) != 1 or len(matches[0]) != 25 or not set(matches[0]) <= set("1234"):
        raise ValueError("unexpected national key layout")
    if len({n for n, _ in choices}) != len(choices) or any(
        not 1 <= n <= 25 or value not in (1, 2, 3, 4) for n, value in choices
    ):
        raise ValueError("invalid frozen choices")
    return sum(str(value) == matches[0][n - 1] for n, value in choices)


def check(directory, export, model_dir=None, nli_dir=None, national_key=None):
    data = json.loads(BASELINE.read_text(encoding="utf-8"))
    excluded = Exclusions(export)
    search = local_index(model_dir)
    model = None
    if nli_dir is not None:
        baseline = json.loads(
            BASELINE.with_name("exam_nli_baseline.json").read_text(encoding="utf-8")
        )
        model = KoreanNLI(nli_dir)
        if (baseline["model"], baseline["revision"]) != (MODEL, REVISION) or audit(
            model
        ) != baseline["audit"]:
            raise ValueError("NLI model or authored pair scores changed")
        print("PASS NLI contrast sets")
    for paper, record in data.items():
        year = paper[:4]
        path = directory / (paper + ".pdf")
        if sha256(path.read_bytes()).hexdigest() != record["pdf_digest"]:
            raise ValueError(f"{year} source differs from {record['source']}")
        text = subprocess.check_output(["pdftotext", "-raw", str(path.resolve()), "-"]).decode(
            "utf-8"
        )
        frozen = []
        result = probe(
            parse_paper(text, int(year)),
            int(year),
            exclusions=excluded,
            retriever=search,
            raw_paper=True,
            on_frozen=frozen.extend,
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
        if paper == "2026" and national_key is not None:
            if sha256(national_key.read_bytes()).hexdigest() != record["key_pdf_digest"]:
                raise ValueError("national final key digest mismatch")
            key = subprocess.check_output(
                ["pdftotext", "-layout", str(national_key.resolve()), "-"]
            ).decode("utf-8")
            correct = compare_booklet(key, frozen)
            print("2026 diagnostic correct/answered", correct, len(frozen))
            if len(frozen) != result["answered"] or correct != record["key_matches"]:
                raise ValueError("national diagnostic score changed")
        if paper == "2026" and model is not None:
            cross = probe(
                parse_paper(text, int(year)),
                int(year),
                exclusions=excluded,
                nli=model,
                raw_paper=True,
            )
            if cross != dict(record["sparse"], model_review=baseline["paper_2026_review"]):
                raise ValueError(f"{year} NLI probe changed: {cross}")
            print("PASS NLI review", cross["model_review"])
        print(
            paper,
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
    cli.add_argument("--nli-dir", type=Path, help="Replay NLI contrasts and 2026 sparse review")
    cli.add_argument(
        "--national-key",
        type=Path,
        help="Optional 2026 national final key PDF, read only after replay",
    )
    args = cli.parse_args()
    check(args.papers, args.export, args.model_dir, args.nli_dir, args.national_key)
