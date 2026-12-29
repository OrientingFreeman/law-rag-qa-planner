"""Reproduce the fixed development split without supplying a key to prediction."""

import argparse
from pathlib import Path
import json
from law_rag.reasoning.exam_authorities import AuthorityIndex
from law_rag.reasoning.exam_evaluation import digest
from law_rag.reasoning.exam_precedent_sources import load_cases
from law_rag.reasoning.exam_precedents import PrecedentIndex
from law_rag.reasoning.exam_sources import load
from .check_exam_case_application import BASE, EXPECTED as PRIOR, read, Exclusions
from .check_exam_case_llm import EXPECTED as LAST
from .evaluate_choices import probe

EXPECTED = BASE.with_name("exam_reviewed_baseline.json")


def replay(cache, precedents, development, export, supplement=None):
    extra = load_cases(supplement, supplement=True) if supplement else None
    docs = load(cache)
    cases = load_cases(precedents)
    lc = Exclusions(export)
    before = json.loads(PRIOR.read_text())
    last = json.loads(LAST.read_text())["papers"]
    results = {}
    indexes = {}
    for name, entry in json.loads(BASE.read_text())["papers"].items():
        rows = read(development, name, entry["digest"])
        year = int(name[:4])
        if year not in indexes:
            indexes[year] = PrecedentIndex(cases, year)
        args = dict(
            raw_paper=True,
            bank=AuthorityIndex(docs, year),
            precedents=indexes[year],
            exclusions=lc,
            authority_trace=True,
            apply_cases=True,
        )
        prior = probe(rows, year, **args)
        if (
            digest(prior["authority_trace"]) != before[name]["trace"]
            or prior["prediction_digest"] != last[name]["prediction_digest"]
            or last[name]["fresh"]
        ):
            raise ValueError("prior trace or model prediction drift")
        answers = []
        r = probe(
            rows, year, reviewed_rules=True, supplement=extra, on_frozen=answers.extend, **args
        )
        fresh = []
        for a, b in zip(prior["authority_trace"], r["authority_trace"], strict=True):
            if a["unit"] != b["unit"] or a.get("truth") is not None and a != b:
                raise ValueError("unit or prior decision changed")
            if a.get("truth") is None and b.get("truth") is not None:
                audit = b["reviewed"]
                if (
                    audit["reason"] != "verified"
                    or not audit["proofs"]
                    or not all(p["anchors"] for p in audit["proofs"])
                ):
                    raise ValueError("missing evidence")
                fresh.append([b["unit"], b["truth"], [p["rule"] for p in audit["proofs"]]])
        if (
            r["proposed"] != prior["proposed"] + len(fresh)
            or r["reviewed"]["resolved"] != len(fresh)
            or r["answered"] < prior["answered"]
            or any(
                r[k] != prior[k]
                for k in ("application", "precedents", "discovery", "units", "questions")
            )
        ):
            raise ValueError("incorrect attribution")
        results[name] = {
            k: r[k] for k in ("questions", "units", "proposed", "answered", "prediction_digest")
        }
        results[name].update(fresh=fresh, trace=digest(r["authority_trace"]), answers=answers)
    if sum(r["units"] for r in results.values()) != 184:
        raise ValueError("development denominator changed")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("cache", "precedents", "development", "export"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--supplement", type=Path)
    parser.add_argument("--check", action="store_true")
    args = vars(parser.parse_args())
    check = args.pop("check")
    results = replay(**args)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    if check and digest(results) != digest(json.loads(EXPECTED.read_text())):
        raise SystemExit("reviewed regression")
