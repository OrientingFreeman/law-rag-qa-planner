"""Compare source retrieval and proposition coverage without opening a single answer key."""

import argparse
import json
from pathlib import Path
from hashlib import sha256
import subprocess

from law_rag.reasoning.exam_authorities import AuthorityIndex, load
from law_rag.reasoning.exam_search import index
from tools.evaluate_choices import probe
from tools.exam_holdout import Exclusions, parse_paper

BASE = Path(__file__).resolve().parents[1] / "evaluation/datasets/exam_authority_baseline.json"
# One relevant authority for the main issue of the first option. Relevance
# alone does not dispose of a compound claim or identify the correct option.
TARGETS = {
    1: {"2000도5701", "2002모81"},
    3: {"201-2"},
    4: {"252"},
    5: {"221"},
    7: {"298"},
    8: {"106"},
    9: {"266"},
    11: {"146", "151"},
    13: {"301"},
    21: {"318-2"},
    24: {"449"},
}


def retrieval(rows, bank):
    found = {}
    for n, wanted in TARGETS.items():
        text = rows[n - 1][1]
        old = [set(x["references"]) for x in index().search(text, bank.year, 5)]
        new = [{u.ref} for u, _ in bank.rank(text, 5)]

        def position(groups):
            return next((i for i, refs in enumerate(groups, 1) if refs & wanted), None)

        found[str(n)] = dict(legacy=position(old), authority=position(new), targets=sorted(wanted))
    return dict(
        queries=len(found),
        positions=found,
        **{
            name: {str(k): sum((r[name] or 6) <= k for r in found.values()) for k in (1, 3, 5)}
            for name in ("legacy", "authority")
        },
    )


def measure(path, year, bank, excluded, diagnostic):
    rows = parse_paper(
        subprocess.check_output(["pdftotext", "-raw", str(path.resolve()), "-"]).decode(), year
    )
    result = {}
    for key, idx in (("baseline", None), ("expanded", bank)):
        report = probe(rows, year, exclusions=excluded, bank=idx, raw_paper=True)
        result[key] = {
            k: v
            for k, v in report.items()
            if k
            in {
                "questions",
                "units",
                "proposed",
                "answered",
                "excluded_questions",
                "prediction_digest",
                "cohort_digest",
                "authority_review",
                "methods",
            }
        }
    if diagnostic:
        if result["baseline"]["excluded_questions"]:
            raise ValueError("diagnostic questions overlap development")
        result["retrieval"] = retrieval(rows, bank)
    return result


def check(path, folder, export):
    expected = json.loads(BASE.read_text("utf-8"))
    docs = load(path)
    excluded = Exclusions(export)
    for paper, entry in expected["papers"].items():
        pdf = folder / (paper + ".pdf")
        if sha256(pdf.read_bytes()).hexdigest() != entry["digest"]:
            raise ValueError("paper differs from " + entry["source"])
        year = int(paper[:4])
        bank = AuthorityIndex(docs, year)
        if year == 2026 and bank.summary() != expected["knowledge"]:
            raise ValueError("source corpus changed or incomplete")
        actual = measure(pdf, year, bank, excluded, paper == "2026-military")
        if actual != entry["result"]:
            raise ValueError(f"{paper} regression: {actual}")
        print(paper, actual["expanded"]["authority_review"])
    print("PASS authority discovery")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("papers", type=Path)
    parser.add_argument("export", type=Path)
    args = parser.parse_args()
    check(args.cache, args.papers, args.export)
