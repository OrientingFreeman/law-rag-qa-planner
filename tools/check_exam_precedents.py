"""Replay the stage-30 cohorts, separating candidate retrieval from new decisions."""

import argparse
import json
from pathlib import Path

from law_rag.reasoning.exam_authorities import AuthorityIndex
from law_rag.reasoning.exam_evaluation import digest
from law_rag.reasoning.exam_precedent_sources import load_cases, summary
from law_rag.reasoning.exam_precedents import PrecedentIndex, REVIEWED, forms
from law_rag.reasoning.exam_sources import load
from .check_exam_coverage import BASE, GRADE7, NEW_PAPER, add_paper, read
from .check_exam_discovery import EXPECTED
from .exam_holdout import Exclusions
from .evaluate_choices import probe

# Authored probes of retrieval, not independent accuracy labels.
QUERIES = (
    ("임의동행으로 수사기관에 연행된 피내사자와 변호인의 접견", "96모18"),
    ("재판 이유만을 다투는 검사의 불복", "92모21"),
    ("통신제한조치의 기간을 연장하면서 원래 허가 범위를 넘은 경우", "99도2317"),
    ("공소기각 판결에 불복한 피고인의 상소이익", "97도1211"),
    ("탄핵증거에 필요한 엄격한 증거능력", "85도441"),
    ("현행범 체포 현장에서 휴대전화를 임의제출받은 사안", "2019도13290"),
    ("피고인이 범행을 자인했다는 제3자의 진술과 자백 보강", "2007도10937"),
    ("영장청구에 대한 판사의 재판과 준항고 가능성", "2006모646"),
)


def measure(rows, bank, index, excluded, old):
    args = dict(raw_paper=True, bank=bank, exclusions=excluded, authority_trace=True)
    prior = probe(rows, bank.year, discover=True, **args)
    if (
        digest(prior["authority_trace"]) != old["trace"]
        or prior["prediction_digest"] != old["prediction_digest"]
    ):
        raise ValueError("stage 30 drift")
    result = probe(rows, bank.year, precedents=index, **args)
    trace = result["authority_trace"]
    new = []
    for a, b in zip(prior["authority_trace"], trace, strict=True):
        if a["unit"] != b["unit"] or a.get("truth") is not None and a != b:
            raise ValueError("previous decision changed")
        if a.get("truth") is None and b.get("truth") is not None:
            keys = b["precedent"]["proofs"]
            if not keys or any(k not in REVIEWED for k in keys):
                raise ValueError("unreviewed proof")
            new.append(b["unit"])
    if len(new) != result["precedents"]["resolved"] or result["proposed"] != old["proposed"] + len(
        new
    ):
        raise ValueError("decision count mismatch")
    if not new and result["prediction_digest"] != old["prediction_digest"]:
        raise ValueError("selection drift")
    return dict(
        **{k: result[k] for k in ("units", "questions", "answered", "proposed", "precedents")},
        fresh=new,
        trace=digest(trace),
    )


def contrast(bank, index):
    """Generated contrasts exercise orientation and scope, not generalization."""
    pairs = {}
    for key in REVIEWED:
        u = index.bank.units[key]
        if index.reason(u) != "reviewed_pair":
            raise ValueError("review authorization or precedent status changed")
        pair = forms(u.title)
        pairs[pair] = index.row(u)["rule"]["stance"] == "적극"
    resolved = 0
    for (positive, negative), value in pairs.items():
        row = ["다음 설명 중 옳은 것은?", positive, negative, "항상" + positive, "항상" + negative]
        result = probe([row], bank.year, bank=bank, precedents=index, authority_trace=True)
        if [t.get("truth") for t in result["authority_trace"]] != [value, not value, None, None]:
            raise ValueError("polarity or scope regression")
        resolved += result["precedents"]["resolved"]
    return dict(pairs=len(pairs), resolved=resolved)


def replay(cache, precedents, development, grade7, export):
    docs = load(cache)
    cases = load_cases(precedents)
    expected = json.loads(EXPECTED.read_text("utf8"))["papers"]
    lc = Exclusions(export)
    separate = Exclusions(export)
    results = {}
    indexes = {}
    for name, entry in json.loads(BASE.read_text("utf8"))["papers"].items():
        rows = read(development, name, entry["digest"])
        add_paper(separate, rows)
        year = int(name[:4])
        if year not in indexes:
            indexes[year] = PrecedentIndex(cases, year)
        results[name] = measure(rows, AuthorityIndex(docs, year), indexes[year], lc, expected[name])
    for name, entry in json.loads(GRADE7.read_text("utf8")).items():
        add_paper(separate, read(grade7, name, entry["pdf_digest"]))
    results["2021"] = measure(
        read(grade7, "2021", NEW_PAPER),
        AuthorityIndex(docs, 2021),
        PrecedentIndex(cases, 2021),
        separate,
        expected["2021"],
    )
    ranks = []
    for query, ref in QUERIES:
        ranked = indexes[2026].search(query, 5)
        ranks.append(
            next((i for i, item in enumerate(ranked, 1) if item["reference"] == ref), None)
        )
    return dict(
        corpus=summary(cases),
        ranks=ranks,
        papers=results,
        contrasts=contrast(AuthorityIndex(docs, 2026), indexes[2026]),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "precedents", "development", "grade7", "export"):
        parser.add_argument(name, type=Path)
    result = replay(**vars(parser.parse_args()))
    print(json.dumps(result, indent=2))
    if result != json.loads(EXPECTED.with_name("exam_precedent_baseline.json").read_text("utf8")):
        raise SystemExit("stage 31 regression")
