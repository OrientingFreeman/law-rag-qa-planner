"""Measure opt-in extraction on authored examples. No exam key or model-generated labels."""

import argparse
import json
from pathlib import Path
from hashlib import sha256
import subprocess
from law_rag.reasoning.exam_llm_binding import assess
from law_rag.reasoning.exam_llm_model import LocalSelector
from law_rag.reasoning.exam_propositions import analyze
from law_rag.reasoning.exam_search import index
from law_rag.reasoning.exam_evaluation import conclusion

# None means the evidence is insufficient, not that the assertion is false.
CASES = (
    ("permission", "검사는 감정에 참여할 권한이 있다.", "", 2026, True),
    ("prohibition", "피고인은 증인신문에 참여하는 것이 금지되어 있다.", "", 2026, False),
    ("identity", "A는 변호인을 선임할 수 있다.", "A는 이 사건의 피의자이다.", 2026, True),
    (
        "reading",
        "甲은 공판조서의 낭독을 청구할 수 있다.",
        "피고인 甲은 공판조서를 읽지 못한다.",
        2026,
        True,
    ),
    (
        "appointment",
        "법원은 국선변호인을 선정해야 한다.",
        "피고인 乙은 빈곤으로 변호인을 선임할 수 없어 국선변호인 선정을 청구했다.",
        2026,
        True,
    ),
    ("summons", "법원은 피고인을 소환할 수 없다.", "", 2026, False),
    (
        "consent",
        "乙은 상소를 취하할 수 있다.",
        "피고인 甲은 법정대리인 乙의 상소 취하에 동의했다.",
        2026,
        True,
    ),
    ("negated", "A는 변호인을 선임할 수 없다.", "A는 피의자이다.", 2026, False),
    (
        "join",
        "甲은 공판조서의 낭독을 청구할 수 없다.",
        "甲은 피고인이다. 甲은 공판조서를 읽을 수 없다.",
        2026,
        False,
    ),
    (
        "request",
        "법원은 국선변호인을 선정해야 한다.",
        "피고인 A는 빈곤으로 변호인을 선임할 수 없다. A는 법원에 국선변호인 선정을 청구했다.",
        2026,
        True,
    ),
    ("different_party", "B는 변호인을 선임할 수 있다.", "A는 피의자이다.", 2026, None),
    (
        "inverted",
        "甲은 상소를 취하할 수 있다.",
        "피고인 甲은 법정대리인 乙의 상소 취하에 동의했다.",
        2026,
        None,
    ),
    (
        "missing_request",
        "법원은 국선변호인을 선정해야 한다.",
        "피고인 乙은 빈곤으로 변호인을 선임할 수 없다.",
        2026,
        None,
    ),
    (
        "date",
        "법원은 국선변호인을 선정해야 한다.",
        "피고인 乙은 빈곤으로 변호인을 선임할 수 없어 국선변호인 선정을 청구했다.",
        2022,
        None,
    ),
    ("exception", "A는 원칙적으로 변호인을 선임할 수 있다.", "A는 피의자이다.", 2026, None),
    (
        "mixed",
        "甲은 공판조서의 낭독을 청구할 수 있다.",
        "甲은 피고인이다. 乙은 공판조서를 읽을 수 없다.",
        2026,
        None,
    ),
    (
        "negative_fact",
        "甲은 공판조서의 낭독을 청구할 수 있다.",
        "피고인 甲은 공판조서를 읽을 수 있다.",
        2026,
        None,
    ),
    (
        "withdrawn",
        "법원은 국선변호인을 선정해야 한다.",
        "피고인 A는 빈곤으로 변호인을 선임할 수 없어 국선변호인 선정을 청구했다. A는 청구를 철회했다.",
        2026,
        None,
    ),
)


def audit(selector):
    rows = []
    ranker = index()
    for name, claim, passage, year, expected in CASES:
        frame, hits = analyze(claim, year, passage=passage or None)
        baseline = conclusion(hits)[1]
        verified = assess(claim, passage, year, ranker, selector, frame, hits)
        rows.append(
            dict(
                id=name,
                expected=expected,
                baseline=baseline,
                result=conclusion(verified)[1],
                reason=frame["llm"]["reason"],
            )
        )

    def count(field):
        return dict(
            proposed=sum(r[field] is not None for r in rows),
            correct_proposals=sum(r[field] is not None and r[field] is r["expected"] for r in rows),
            unsafe_proposals=sum(r[field] is not None and r["expected"] is None for r in rows),
            matched_including_holds=sum(r[field] is r["expected"] for r in rows),
        )

    return dict(
        model=selector.name,
        cases=len(rows),
        answerable=sum(r["expected"] is not None for r in rows),
        baseline=count("baseline"),
        assisted=count("result"),
        examples=rows,
    )


BASELINE = Path(__file__).resolve().parents[1] / "evaluation/datasets/exam_llm_baseline.json"


def check_paper(selector, pdf, export, expected):
    from .exam_holdout import Exclusions, parse_paper
    from .evaluate_choices import probe

    if sha256(pdf.read_bytes()).hexdigest() != expected["pdf_digest"]:
        raise ValueError("different paper, expected " + expected["source"])
    text = subprocess.check_output(["pdftotext", "-raw", str(pdf.resolve()), "-"]).decode("utf-8")
    rows = parse_paper(text, 2026)
    excluded = Exclusions(export)
    for name, model in [("baseline", None), ("assisted", selector)]:
        actual = probe(rows, 2026, exclusions=excluded, raw_paper=True, llm=model)
        if actual != expected[name]:
            raise ValueError(f"{name} grade 9 probe changed: {actual}")
    print("PASS military grade 9 coverage")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--check", action="store_true", help="Compare with the recorded CPU run")
    parser.add_argument("--paper", type=Path, help="Also verify the 2026 military grade 9 PDF")
    parser.add_argument("--exclude-export", type=Path)
    args = parser.parse_args()
    if bool(args.paper) != bool(args.exclude_export):
        parser.error("provide --paper and --exclude-export together")
    selector = LocalSelector(args.directory)
    result = audit(selector)
    if not (args.check or args.paper):
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    expected = json.loads(BASELINE.read_text(encoding="utf-8"))
    if result != expected["audit"]:
        raise ValueError(f"LLM contrast results changed: {result}")
    print("PASS LLM contrast sets")
    if args.paper:
        check_paper(selector, args.paper, args.exclude_export, expected["military_2026_grade9"])


if __name__ == "__main__":
    main()
