"""Replay discovery and test retrieval separately from proof and answer selection."""

import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import re
import subprocess
from hashlib import sha256

from law_rag.reasoning.exam_authorities import AuthorityIndex
from law_rag.reasoning.exam_sources import load
from law_rag.reasoning.exam_evaluation import digest
from law_rag.reasoning.exam_issue_search import discover
from law_rag.reasoning.exam_issue_inference import infer
from law_rag.reasoning.exam_entailment import YES, NO
from tools.check_exam_coverage import (
    BASE,
    BASELINE,
    GRADE7,
    EXPECTED as PREVIOUS,
    NEW_PAPER,
    KEYS,
    add_paper,
    read,
    indirect,
)
from tools.check_exam_requirements import score
from tools.exam_holdout import Exclusions
from tools.evaluate_choices import probe

EXPECTED = BASE.with_name("exam_discovery_baseline.json")
# Authored topic checks, not exam labels. Require at least one relevant
# article or docket per query. Keep all misses in the denominator.
CHECKS = (
    ("영장실질심사에서 피의자를 심문하는 시기", "201-2"),
    ("기소 내용을 수정하는 경우의 법원 허가", "298"),
    ("수사기록을 보여 달라는 신청", "266-3"),
    ("공판준비기일에서 피고인도 출석", "266-8"),
    ("재판준비 과정에서 당사자 서면의 제출", "266-6"),
    ("증거를 미리 확보하는 절차", "184"),
    ("공판에서 증언하지 않을 권리를 설명", "160"),
    ("저장매체에 있는 디지털 자료 복제", "106"),
    ("법관을 배제할 사유", "17"),
    ("피고인의 말을 전해들은 사람의 전문진술", "316"),
    ("위법수집증거와 2차적 증거의 효력", "2007도3061"),
    ("녹화 화면으로 기억을 환기", "318-2"),
    ("형량을 높일 수 없는 항소", "368"),
    ("사건을 마친 뒤 종결한 변론을 다시 열기", "305"),
    ("긴급체포 요건에 대한 수사기관의 재량", "2002모81"),
    ("간접증거로 자백을 뒷받침하는 보강증거", "2017도17628"),
)


def retrieval(bank):
    rows = []
    for text, ref in CHECKS:
        route = discover(bank, text)

        def position(keys):
            return next((i for i, k in enumerate(keys, 1) if bank.units[k].ref == ref), None)

        rows.append([position(route.report["initial"]), position([u.key for u in route.ranked])])
    return dict(
        count=len(rows),
        before=sum(bool(a) for a, b in rows),
        after=sum(bool(b) for a, b in rows),
        ranks=rows,
        query_digest=digest(CHECKS),
    )


def removal_checks(bank, rows, item):
    """Each cited unit must be necessary for these frozen multi-source proofs."""
    keys = {key for proof in item["discovery"]["proofs"] for key in proof["sources"]}
    if len(keys) < 2:
        return 0
    m = re.fullmatch(r"probe-([1-9]\d*):([1-4])", item["unit"])
    if not m:
        raise ValueError("expected a numbered multi-source option")
    text = rows[int(m[1]) - 1][int(m[2])]
    route = discover(bank, text)
    if infer(bank, text, route)[0] != (YES if item["truth"] else NO):
        raise ValueError("cannot reproduce full proof")
    for key in sorted(keys):
        reduced = replace(route, pool=[u for u in route.pool if u.key != key])
        if infer(bank, text, reduced)[0] in (YES, NO):
            raise ValueError("inspect redundant or unsupported citation " + key)
    return len(keys)


def measure(bank, rows, exclusions, old):
    args = dict(raw_paper=True, bank=bank, exclusions=exclusions, authority_trace=True)
    baseline = probe(rows, bank.year, expand=True, **args)
    if (
        digest(baseline["authority_trace"]) != old["audit"]
        or baseline["prediction_digest"] != old["predictions"]
    ):
        raise ValueError("stage 29 baseline changed")
    selected = []
    result = probe(rows, bank.year, discover=True, on_frozen=selected.extend, **args)
    trace = result["authority_trace"]
    fresh = []
    removed = 0
    low = Counter()
    for prior, item in zip(baseline["authority_trace"], trace, strict=True):
        if prior["unit"] != item["unit"] or (prior.get("truth") is not None and prior != item):
            raise ValueError("prior conclusion or input changed")
        if prior.get("truth") is None and item.get("truth") is not None:
            if not item["discovery"]["proofs"]:
                raise ValueError("unsubstantiated projection")
            fresh.append((item["unit"], item["truth"]))
            removed += removal_checks(bank, rows, item)
        if prior.get("diagnosis", {}).get("category") == "weak_overlap":
            r = item["discovery"]
            low["count"] += 1
            low["resolved"] += item.get("truth") is not None
            low["improved"] += r["after"] > r["before"]
            low["worse"] += r["after"] < r["before"]
            low["fallback"] += r["fallback"]
            for k in ("before", "after"):
                low[k] += 100 * r[k] >= 45 * r["total"]
                low[k + "_sum"] += round(1_000_000 * r[k] / r["total"])
    if (
        len(fresh) != result["discovery"]["resolved"]
        or len(fresh) != result["proposed"] - old["proposed"]
    ):
        raise ValueError("unaccounted discovery")
    out = {
        k: result[k]
        for k in (
            "units",
            "questions",
            "answered",
            "proposed",
            "excluded_questions",
            "cohort_digest",
            "prediction_digest",
            "discovery",
        )
    }
    out.update(
        weak=dict(low), trace=digest(trace), selected=digest(selected), removal_checks=removed
    )
    return out, (tuple(selected), tuple(fresh), tuple(row[0] for row in rows))


def replay(cache, development, grade7, export):
    docs = load(cache)
    base = json.loads(BASE.read_text("utf8"))
    prior = json.loads(PREVIOUS.read_text("utf8"))["papers"]
    lc = Exclusions(export)
    separate = Exclusions(export)
    results = {}
    frozen = {}
    for name, entry in base["papers"].items():
        rows = read(development, name, entry["digest"])
        add_paper(separate, rows)
        bank = AuthorityIndex(docs, int(name[:4]))
        if bank.year == 2026 and bank.summary() != base["knowledge"]:
            raise ValueError("source drift")
        results[name], frozen[name] = measure(bank, rows, lc, prior[name])
    for name, entry in json.loads(GRADE7.read_text("utf8")).items():
        add_paper(separate, read(grade7, name, entry["pdf_digest"]))
    results["2021"], _ = measure(
        AuthorityIndex(docs, 2021), read(grade7, "2021", NEW_PAPER), separate, prior["2021"]
    )
    return dict(papers=results, retrieval=retrieval(AuthorityIndex(docs, 2026))), frozen


def verify_keys(keys, frozen):
    sources = dict(KEYS)
    sources["2026-military"] = (
        "military-key.pdf",
        "9급",
        json.loads(BASELINE.read_text("utf8"))["key_digest"],
    )
    checked = consistent = 0
    for name, (chosen, fresh, stems) in frozen.items():
        if not fresh and not chosen:
            continue
        filename, form, checksum = sources[name]
        file = keys / filename
        if sha256(file.read_bytes()).hexdigest() != checksum:
            raise ValueError("unexpected answer key")
        key = subprocess.check_output(["pdftotext", "-layout", str(file.resolve()), "-"]).decode()
        units = []
        for uid, truth in fresh:
            m = re.fullmatch(r"probe-(\d+):([1-4])", uid)
            if not m:
                raise ValueError("not a numbered option")
            n, j = map(int, m.groups())
            units.append((n, j, stems[n - 1], truth))
        checked += len(units)
        consistent += indirect(key, form, units)
        if chosen:
            if form != "9급":
                raise ValueError("no scoring protocol for this selection")
            outcome = score(key, chosen, fresh, [s.partition("?")[0] for s in stems])
            print(name, outcome)
            if outcome["correct"] != outcome["answered"]:
                raise ValueError("inspect question-level regression")
    print("indirect agreement", consistent, checked)
    if checked != consistent:
        raise ValueError("inspect answer consistency")


def check(cache, development, grade7, export, keys=None):
    result, frozen = replay(cache, development, grade7, export)
    if result != json.loads(EXPECTED.read_text("utf8")):
        raise ValueError("changed stage 30 predictions or search trace")
    low = Counter()
    removal = 0
    for name, row in result["papers"].items():
        if name != "2021":
            low.update(row["weak"])
            removal += row["removal_checks"]
        print(
            name,
            "proposed/units",
            row["proposed"],
            row["units"],
            "answered/questions",
            row["answered"],
            row["questions"],
        )
    sample = result["retrieval"]
    print(
        "authored target@8 before/after/total", sample["before"], sample["after"], sample["count"]
    )
    print("weak overlap improved/resolved/total", low["improved"], low["resolved"], low["count"])
    print(
        "weak overlap mean before/after",
        *(round(low[k + "_sum"] / low["count"] / 10000, 2) for k in ("before", "after")),
    )
    print("source removal checks", removal)
    if keys:
        verify_keys(keys, frozen)
    print("PASS issue discovery")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("cache", "development", "grade7", "export"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--keys", type=Path)
    check(**vars(parser.parse_args()))
