"""Replay the same cohorts as stage 31. Freeze all traces before optional key checks."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

from law_rag.reasoning.exam_authorities import AuthorityIndex
from law_rag.reasoning.exam_evaluation import digest
from law_rag.reasoning.exam_precedent_sources import load_cases
from law_rag.reasoning.exam_precedents import PrecedentIndex
from law_rag.reasoning.exam_sources import load
from law_rag.reasoning.exam_conditions import asks_unavailability
from .check_exam_coverage import BASE, BASELINE, KEYS, GRADE7, NEW_PAPER, add_paper, read, indirect
from .evaluate_choices import probe
from .exam_holdout import Exclusions

PREVIOUS = BASE.with_name("exam_precedent_baseline.json")
EXPECTED = BASE.with_name("exam_application_baseline.json")


def measure(rows, bank, index, excluded, old):
    args = dict(
        raw_paper=True, bank=bank, precedents=index, exclusions=excluded, authority_trace=True
    )
    prior = probe(rows, bank.year, **args)
    if digest(prior["authority_trace"]) != old["trace"]:
        raise ValueError("stage 31 drift")
    result = probe(rows, bank.year, apply_cases=True, **args)
    trace = result["authority_trace"]
    fresh = []
    for a, b in zip(prior["authority_trace"], trace, strict=True):
        if a["unit"] != b["unit"] or a.get("truth") is not None and a != b:
            raise ValueError("prior decision or unit changed")
        if a.get("truth") is None and b.get("truth") is not None:
            audit = b["application"]
            ids = [x["id"] for x in audit["proofs"]]
            if (
                not ids
                or audit["reason"] != "verified"
                or any(k not in index.bank.units for k in ids)
            ):
                raise ValueError("missing proof")
            fresh.append((b["unit"], b["truth"], ids))
    if (
        len(fresh) != result["application"]["resolved"]
        or result["proposed"] != old["proposed"] + len(fresh)
        or result["answered"] < old["answered"]
        or result["precedents"] != old["precedents"]
    ):
        raise ValueError("stage attribution changed")
    return dict(
        **{
            k: result[k]
            for k in (
                "units",
                "questions",
                "answered",
                "proposed",
                "application",
                "prediction_digest",
            )
        },
        fresh=fresh,
        trace=digest(trace),
    )


def replay(cache, precedents, development, grade7, export, *, baseline=PREVIOUS, evaluate=measure):
    docs = load(cache)
    cases = load_cases(precedents)
    expected = json.loads(baseline.read_text("utf8"))
    if "papers" in expected:
        expected = expected["papers"]
    lc = Exclusions(export)
    separate = Exclusions(export)
    results = {}
    papers = {}
    indexes = {}
    for name, entry in json.loads(BASE.read_text("utf8"))["papers"].items():
        rows = papers[name] = read(development, name, entry["digest"])
        add_paper(separate, rows)
        year = int(name[:4])
        if year not in indexes:
            indexes[year] = PrecedentIndex(cases, year)
        results[name] = evaluate(
            rows, AuthorityIndex(docs, year), indexes[year], lc, expected[name]
        )
    for name, entry in json.loads(GRADE7.read_text("utf8")).items():
        add_paper(separate, read(grade7, name, entry["pdf_digest"]))
    rows = papers["2021"] = read(grade7, "2021", NEW_PAPER)
    results["2021"] = evaluate(
        rows, AuthorityIndex(docs, 2021), PrecedentIndex(cases, 2021), separate, expected["2021"]
    )
    return results, papers


def check_keys(folder, results, papers, *, sources=None):
    sources = dict(KEYS if sources is None else sources)
    sources["2026-military"] = (
        "military-key.pdf",
        "9급",
        json.loads(BASELINE.read_text("utf8"))["key_digest"],
    )
    counts = Counter()
    for name, result in results.items():
        if not result["fresh"]:
            continue
        filename, form, checksum = sources[name]
        path = folder / filename
        if sha256(path.read_bytes()).hexdigest() != checksum:
            raise ValueError("unexpected final key")
        key = subprocess.check_output(["pdftotext", "-layout", str(path.resolve()), "-"]).decode()
        for uid, truth, _ in result["fresh"]:
            question, label = uid.removeprefix("probe-").split(":")
            n = int(question)
            head, *options = papers[name][n - 1]
            if label.isdigit():
                ok = indirect(key, form, [(n, int(label), head, truth)])
            else:
                if form == "9급":
                    if not asks_unavailability(head.partition("?")[0] + "?"):
                        raise ValueError("unsupported military combination")
                    subject, count = "형사소송법", 25
                else:
                    if not re.search(r"옳은 것만을 모두 고르면\?", head):
                        raise ValueError("unsupported combination")
                    subject, count = "형사소송법개론", 20
                lines = [
                    s.split()[3:]
                    for s in key.splitlines()
                    if re.match(rf"^\s*\d+\s+{subject}\s+{form}\s+", s)
                ]
                if len(lines) != 1 or len(lines[0]) != count or set(lines[0]) - set("1234"):
                    raise ValueError("unexpected final key layout")
                chosen = options[int(lines[0][n - 1]) - 1]
                if not re.fullmatch("[ㄱ-ㅎ](?:, *[ㄱ-ㅎ])*", chosen):
                    raise ValueError("unsupported option format")
                ok = truth == (label in chosen)
            counts["checked"] += 1
            counts["consistent"] += ok
    if counts["consistent"] != counts["checked"]:
        raise ValueError("inspect answer consistency")
    return dict(counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "precedents", "development", "grade7", "export"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--keys", type=Path)
    args = vars(parser.parse_args())
    keys = args.pop("keys")
    results, papers = replay(**args)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    if digest(results) != digest(json.loads(EXPECTED.read_text("utf8"))):
        raise SystemExit("stage 32 regression")
    if keys:
        print(check_keys(keys, results, papers))
