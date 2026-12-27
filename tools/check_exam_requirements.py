"""Replay the stage 28 cohort. Only read the optional key after all predictions are frozen."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

from law_rag.reasoning.exam_authorities import AuthorityIndex
from law_rag.reasoning.exam_sources import load
from law_rag.reasoning.exam_evaluation import digest
from tools.check_exam_authorities import BASE
from tools.evaluate_choices import probe
from tools.exam_holdout import Exclusions, parse_paper

BASELINE = BASE.with_name("exam_requirements_baseline.json")
MILITARY = "2026-military"


def predict(folder, cache, export):
    cohort = json.loads(BASE.read_text("utf-8"))
    sources = load(cache)
    exclude = Exclusions(export)
    reports = {}
    for name, entry in cohort["papers"].items():
        path = folder / (name + ".pdf")
        if sha256(path.read_bytes()).hexdigest() != entry["digest"]:
            raise ValueError(f"expected paper from {entry['source']}")
        year = int(name[:4])
        bank = AuthorityIndex(sources, year)
        if year == 2026 and bank.summary() != cohort["knowledge"]:
            raise ValueError("incomplete corpus")
        text = subprocess.check_output(["pdftotext", "-raw", str(path.resolve()), "-"]).decode()
        rows = parse_paper(text, year)
        frozen = []
        report = probe(
            rows,
            year,
            raw_paper=True,
            exclusions=exclude,
            bank=bank,
            align=True,
            authority_trace=True,
            on_frozen=frozen.extend,
        )
        if report["cohort_digest"] != entry["result"]["expanded"]["cohort_digest"]:
            raise ValueError("unexpected cohort")
        trace = report["authority_trace"]
        if len(trace) != report["units"] or len(frozen) != report["answered"]:
            raise ValueError("incomplete audit trail")
        reports[name] = {
            k: report[k]
            for k in (
                "questions",
                "units",
                "answered",
                "proposed",
                "prediction_digest",
                "alignment_review",
            )
        }
        reports[name]["trace_digest"] = digest(trace)
        reports[name]["selection_digest"] = digest(frozen)
        if name == MILITARY:
            selected = tuple(frozen)
            units = tuple(
                (item["unit"], item["truth"]) for item in trace if item.get("truth") is not None
            )
            stems = tuple(row[0].split("?")[0] for row in rows)
    return reports, selected, units, stems


def score(text, selected, units, stems):
    rows = [
        line.split()[3:]
        for line in text.splitlines()
        if re.match(r"^\s*\d+\s+형사소송법\s+9급\s+", line)
    ]
    if len(rows) != 1 or len(rows[0]) != 25 or any(x not in {"1", "2", "3", "4"} for x in rows[0]):
        raise ValueError("ambiguous military grade 9 key")
    key = [int(x) for x in rows[0]]
    if (
        len(stems) != 25
        or len({n for n, _ in selected}) != len(selected)
        or any(
            type(n) is not int
            or type(choice) is not int
            or not 1 <= n <= 25
            or not 1 <= choice <= 4
            for n, choice in selected
        )
    ):
        raise ValueError("invalid predictions")
    correct = sum(choice == key[n - 1] for n, choice in selected)
    # A relative question does not supply independent gold labels for options.
    # Record only agreement with the polarity implied by the single chosen option.
    seen = set()
    comparable = consistent = 0
    for uid, truth in units:
        m = re.fullmatch(r"probe-([1-9][0-9]?):([1-4])", uid)
        if not m or not 1 <= int(m[1]) <= 25 or uid in seen or type(truth) is not bool:
            raise ValueError("invalid option trace")
        seen.add(uid)
        n, position = map(int, m.groups())
        target = re.search(r"가장(적절한|적절하지않은)것은$", re.sub(r"\s", "", stems[n - 1]))
        if not target:
            continue
        comparable += 1
        consistent += truth == ((key[n - 1] == position) == (target[1] == "적절한"))
    return dict(
        answered=len(selected), correct=correct, indirect_units=comparable, consistent=consistent
    )


def check(cache, folder, export, key=None):
    reports, selected, units, stems = predict(folder, cache, export)
    expected = json.loads(BASELINE.read_text("utf-8"))
    if expected["papers"] != reports:
        raise ValueError(f"changed predictions or proof trace: {reports}")
    for name, r in reports.items():
        print(
            name,
            "proposed/units",
            r["proposed"],
            r["units"],
            "answered/questions",
            r["answered"],
            r["questions"],
        )
    if key:
        if sha256(key.read_bytes()).hexdigest() != expected["key_digest"]:
            raise ValueError("different military key")
        text = subprocess.check_output(["pdftotext", "-layout", str(key.resolve()), "-"]).decode()
        scores = score(text, selected, units, stems)
        if scores != expected["diagnostic"]:
            raise ValueError("military diagnostic score changed")
        print(MILITARY, scores)
    print("PASS requirement alignment")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("papers", type=Path)
    parser.add_argument("export", type=Path)
    parser.add_argument("--military-key", type=Path)
    args = parser.parse_args()
    check(args.cache, args.papers, args.export, args.military_key)
