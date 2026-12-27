"""Freeze stage 29 predictions before any optional answer-sheet consistency check."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

from law_rag.reasoning.exam_authorities import AuthorityIndex
from law_rag.reasoning.exam_evaluation import digest
from law_rag.reasoning.exam_sources import load
from law_rag.reasoning.exam_projections import project
from law_rag.reasoning.exam_entailment import YES, NO, UNKNOWN
from tools.check_exam_requirements import BASE, BASELINE
from tools.check_exam_holdout import BASELINE as GRADE7
from tools.exam_holdout import Exclusions, parse_paper
from tools.evaluate_choices import probe

EXPECTED = BASE.with_name("exam_coverage_baseline.json")
NEW_PAPER = "27f7ecd089167b906a0618a3a83b2230efa94a2ed79c1122a5e9f43780c74fce"

# Authored contrast sets exercise approved title/holding pairs and changed facts.
CONTRASTS = [
    ("검사는 재판의 이유만을 다투기 위하여 상소", "할 수 없다", "할 수 있다", "검사는", "피고인은"),
    (
        "피고인의 자백을 내용으로 하는 피고인 아닌 자의 진술은 보강증거가",
        "될 수 없다",
        "될 수 있다",
        "피고인 아닌 자",
        "법관",
    ),
    (
        "직접증거가 아닌 간접증거나 정황증거도 보강증거가",
        "될 수 있다",
        "될 수 없다",
        "간접증거",
        "위법수집증거",
    ),
    (
        "검사의 체포영장 또는 구속영장 청구에 대한 지방법원판사의 재판은 항고나 준항고의 대상이",
        "되지 않는다",
        "된다",
        "체포영장",
        "압수영장",
    ),
    (
        "피고인과 검사 쌍방이 항소하였으나 검사가 항소이유서를 제출하지 않은 경우 불이익변경금지 원칙이",
        "적용된다",
        "적용되지 않는다",
        "검사가",
        "피고인이",
    ),
]


def audit_cases(bank):
    for scope, yes, no, old, new in CONTRASTS:
        for text, label in (
            (scope + yes, YES),
            (scope + no, NO),
            (scope.replace(old, new) + yes, UNKNOWN),
        ):
            actual, _ = project(bank, text, [u for u, _ in bank.rank(text, 8)])
            if actual != label:
                raise ValueError("holding contrast changed: " + scope)
    return len(CONTRASTS) * 3


def read(folder, name, checksum):
    file = folder / (name + ".pdf")
    if sha256(file.read_bytes()).hexdigest() != checksum:
        raise ValueError(f"unexpected paper {name}")
    raw = subprocess.check_output(["pdftotext", "-raw", str(file.resolve()), "-"]).decode()
    return parse_paper(raw, int(name[:4]))


def add_paper(exclusions, rows):
    for head, *options in rows:
        # Include numbered options and separately lettered statements even if
        # a whole question was previously excluded due to a single overlap.
        for body in options + re.split("[ㄱ-ㅎ]\\.", head.partition("?")[2]):
            if body.strip():
                exclusions.add(body)


def compare(rows, bank, excluded, prior=None, frozen=None):
    options = dict(raw_paper=True, exclusions=excluded, bank=bank, authority_trace=True)
    before = probe(rows, bank.year, diagnose=True, **options)
    after = probe(rows, bank.year, expand=True, **options)
    a, b = before["authority_trace"], after["authority_trace"]
    if prior:
        trace = [{k: v for k, v in t.items() if k != "diagnosis"} for t in a]
        if (
            before["prediction_digest"] != prior["prediction_digest"]
            or digest(trace) != prior["trace_digest"]
        ):
            raise ValueError("stage 28 predictions or proof changed")
    for old, new in zip(a, b, strict=True):
        if old["unit"] != new["unit"] or (old.get("truth") is not None and old != new):
            raise ValueError("changed population or previous conclusion")
    d = after["diagnostics"]
    if not (
        len(b) == before["units"] == after["units"]
        and d["initial"] == before["diagnostics"]["initial"]
        and d["diagnosed"] == len(b) - before["proposed"]
        and d["resolved"] == after["proposed"] - before["proposed"]
        and sum(d["remaining"].values()) == len(b) - after["proposed"]
    ):
        raise ValueError("inconsistent unit accounting")
    if frozen is not None:
        for item in b:
            if item.get("truth") is None or "diagnosis" not in item:
                continue
            m = re.fullmatch(r"probe-([1-9]\d?):([1-4])", item["unit"])
            if not m:
                raise ValueError("indirect check supports numbered options only")
            n, position = int(m[1]), int(m[2])
            frozen.append((n, position, rows[n - 1][0], item["truth"]))
    return dict(
        questions=after["questions"],
        units=len(b),
        excluded=after["excluded_questions"],
        previous=before["proposed"],
        proposed=after["proposed"],
        prior_answers=before["answered"],
        answered=after["answered"],
        cohort=digest([bank.year, rows]),
        audit=digest(b),
        predictions=after["prediction_digest"],
        diagnostics=d,
    )


def replay(cache, development, grade7, export, frozen):
    docs = load(cache)
    base = json.loads(BASE.read_text("utf-8"))
    old = json.loads(BASELINE.read_text("utf-8"))["papers"]
    source7 = json.loads(GRADE7.read_text("utf-8"))
    original = Exclusions(export)
    separate = Exclusions(export)
    results = {}
    for name, entry in base["papers"].items():
        rows = read(development, name, entry["digest"])
        add_paper(separate, rows)
        bank = AuthorityIndex(docs, int(name[:4]))
        if bank.year == 2026 and bank.summary() != base["knowledge"]:
            raise ValueError("unexpected sources")
        frozen[name] = []
        results[name] = compare(rows, bank, original, old[name], frozen[name])
    for name, entry in source7.items():
        add_paper(separate, read(grade7, name, entry["pdf_digest"]))
    results["2021"] = compare(read(grade7, "2021", NEW_PAPER), AuthorityIndex(docs, 2021), separate)
    return dict(cases=audit_cases(AuthorityIndex(docs, 2026)), papers=results)


# The form is printed as an image in some papers. These bindings apply only
# to the exact question PDFs verified above, never to other papers of that year.
KEYS = {
    "2024-intro": (
        "2024-key.pdf",
        "가",
        "6d88d7b21eecb0fa433164c82783f8891c42c0ef59065321be34dee16b6fe731",
    ),
    "2025-intro": (
        "2025-key.pdf",
        "나",
        "dc7a6015e695dd756c1013b2cde23a9fcbaa9d25819f9f20904ccf8eca90a272",
    ),
    "2026-intro": (
        "2026-key.pdf",
        "가",
        "74e0fdc70783174ab05bc394a4846d2f28ce5ec9630ba30d7be8def24fc7473b",
    ),
}


def indirect(text, form, frozen):
    subject = r"형사소송법개론" if form != "9급" else r"형사소송법"
    rows = [
        line.split()[3:]
        for line in text.splitlines()
        if re.match(rf"^\s*\d+\s+{subject}\s+{form}\s+", line)
    ]
    count = 25 if form == "9급" else 20
    if len(rows) != 1 or len(rows[0]) != count or set(rows[0]) - set("1234"):
        raise ValueError("unexpected final key layout")
    consistent = 0
    seen = set()
    for n, pos, stem, truth in frozen:
        if not 1 <= n <= count or not 1 <= pos <= 4 or (n, pos) in seen or type(truth) is not bool:
            raise ValueError("invalid new unit")
        seen.add((n, pos))
        m = re.search(
            r"(옳지않은|옳은|가장적절하지않은|가장적절한)것은\?$", re.sub(r"\s", "", stem)
        )
        if not m:
            raise ValueError("not a single-choice polarity stem")
        consistent += truth == ((str(pos) == rows[0][n - 1]) == (m[1] in {"옳은", "가장적절한"}))
    return consistent


def check_keys(folder, frozen):
    keys = dict(KEYS)
    keys["2026-military"] = (
        "military-key.pdf",
        "9급",
        json.loads(BASELINE.read_text("utf-8"))["key_digest"],
    )
    matches = total = 0
    for name, units in frozen.items():
        if not units:
            continue
        filename, form, checksum = keys[name]
        path = folder / filename
        if sha256(path.read_bytes()).hexdigest() != checksum:
            raise ValueError("unexpected key PDF")
        text = subprocess.check_output(["pdftotext", "-layout", str(path.resolve()), "-"]).decode()
        matches += indirect(text, form, units)
        total += len(units)
    print("indirect consistency for new units", matches, total)
    if not matches == total == 9:
        raise ValueError("indirect consistency changed")


def check(cache, development, grade7, export, keys=None):
    frozen = {}
    result = replay(cache, development, grade7, export, frozen)
    if result != json.loads(EXPECTED.read_text("utf-8")):
        raise ValueError("changed coverage or audit trail")
    remaining = Counter()
    for name, row in result["papers"].items():
        if name != "2021":
            remaining.update(row["diagnostics"]["remaining"])
        print(
            name,
            "previous/proposed/units",
            row["previous"],
            row["proposed"],
            row["units"],
            "answered/questions",
            row["answered"],
            row["questions"],
        )
    print("development holds", dict(remaining))
    if keys:
        check_keys(keys, frozen)
    print("PASS coverage diagnostics")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("cache", "development", "grade7", "export"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--keys", type=Path)
    check(**vars(parser.parse_args()))
