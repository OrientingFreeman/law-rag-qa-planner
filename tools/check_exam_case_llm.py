"""Freeze a local model replay against stage 32 before inspecting optional keys."""

import argparse
from functools import partial
import json
from pathlib import Path

from law_rag.reasoning.exam_evaluation import digest
from law_rag.reasoning.exam_llm_model import LocalSelector
from law_rag.reasoning.exam_entailment import YES, NO
from .check_exam_case_application import EXPECTED as PREVIOUS, KEYS, check_keys, replay
from .evaluate_choices import probe

EXPECTED = PREVIOUS.with_name("exam_case_llm_baseline.json")


def measure(rows, bank, index, excluded, old, *, model):
    args = dict(
        raw_paper=True,
        bank=bank,
        precedents=index,
        exclusions=excluded,
        authority_trace=True,
        apply_cases=True,
    )
    prior = probe(rows, bank.year, **args)
    if (
        digest(prior["authority_trace"]) != old["trace"]
        or prior["prediction_digest"] != old["prediction_digest"]
    ):
        raise ValueError("stage 32 drift")
    result = probe(rows, bank.year, case_llm=model, **args)
    fresh = []
    trace = result["authority_trace"]
    for a, b in zip(prior["authority_trace"], trace, strict=True):
        if a["unit"] != b["unit"] or (a.get("truth") is not None and a != b):
            raise ValueError("prior decision or unit changed")
        if a.get("truth") is None and b.get("truth") is not None:
            audit = b["case_llm"]
            key = audit["id"]
            if (
                audit["reason"] != "verified"
                or key not in index.bank.units
                or audit["relation"] != (YES if b["truth"] else NO)
                or b["alignment"]["steps"][0]["sources"] != [key]
            ):
                raise ValueError("missing case proof")
            fresh.append((b["unit"], b["truth"], [key]))
    if (
        len(fresh) != result["case_llm"]["resolved"]
        or result["proposed"] != prior["proposed"] + len(fresh)
        or result["answered"] < prior["answered"]
        or not fresh
        and result["prediction_digest"] != prior["prediction_digest"]
        or any(
            result[k] != prior[k]
            for k in ("application", "precedents", "discovery", "units", "questions")
        )
    ):
        raise ValueError("stage attribution changed")
    return dict(
        **{
            k: result[k]
            for k in ("units", "questions", "proposed", "answered", "prediction_digest", "case_llm")
        },
        fresh=fresh,
        trace=digest(trace),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "precedents", "development", "grade7", "export", "directory"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--keys", type=Path)
    args = vars(parser.parse_args())
    keys = args.pop("keys")
    model = LocalSelector(args.pop("directory"))
    results, papers = replay(**args, baseline=PREVIOUS, evaluate=partial(measure, model=model))
    report = dict(model=model.name, papers=results)
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    if digest(report) != digest(json.loads(EXPECTED.read_text("utf8"))):
        raise SystemExit("stage 33 regression")
    if keys:
        available = KEYS.keys() | {"2026-military"}
        print(check_keys(keys, {k: v for k, v in results.items() if k in available}, papers))
        print("ungraded", sum(len(v["fresh"]) for k, v in results.items() if k not in available))


if __name__ == "__main__":
    main()
