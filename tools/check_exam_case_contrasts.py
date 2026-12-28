"""Run authored polarity and premise mutations through the real, local CLI pipeline."""

import argparse
from pathlib import Path

from law_rag.reasoning.exam_authorities import AuthorityIndex
from law_rag.reasoning.exam_llm_model import LocalSelector
from law_rag.reasoning.exam_precedents import PrecedentIndex
from law_rag.reasoning.exam_precedent_sources import load_cases
from law_rag.reasoning.exam_sources import load
from .evaluate_choices import probe

# These examples are evaluation inputs only. Neither the engine nor retrieval imports them.
EXAMPLES = [
    ("구속영장의 발부가 전심관여에 해당", "하지 아니한다", "한다", "구속영장", "압수영장"),
    (
        "법정에서 탄핵증거로 증거조사를 하지 않은 증거를 탄핵증거로 사용할 수 ",
        "없다",
        "있다",
        "하지 않은",
        "한",
    ),
    (
        "피고인과 검사 양쪽이 항소했으나 검사가 항소이유서를 제출하지 않은 경우, 불이익변경금지의 원칙이 적용",
        "된다",
        "되지 않는다",
        "검사가",
        "피고인이",
    ),
    (
        "항소심이 항소이유에 포함되지 않은 사유로 1심판결을 파기하고 자판한 때에는 항소이유의 당부에 관해 따로 설시하지 않더라도 그에 대한 판단이 있는 것으로 해석할 수 ",
        "있다",
        "없다",
        "포함되지 않은",
        "포함된",
    ),
]


def check(bank, index, model):
    args = dict(bank=bank, authority_trace=True, precedents=index, apply_cases=True)
    supported = held = 0
    for base, pos, neg, original, other in EXAMPLES:
        altered = base.replace(original, other)
        rows = [
            [
                "옳은 것은?",
                base + pos + ".",
                base + neg + ".",
                altered + pos + ".",
                altered + neg + ".",
            ]
        ]
        prior = probe(rows, bank.year, **args)
        result = probe(rows, bank.year, case_llm=model, **args)
        if prior["proposed"] or result["case_llm"]["resolved"] != 2:
            raise ValueError("unexpected attribution")
        for t, expected in zip(result["authority_trace"], (True, False, None, None), strict=True):
            audit = t["case_llm"]
            if t["truth"] is not expected or (
                expected is not None and audit["reason"] != "verified"
            ):
                raise ValueError("unexpected contrast decision " + audit["reason"])
            if expected is None:
                held += 1
            else:
                supported += 1
    return dict(verified=supported, held=held)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "precedents", "directory"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(
        check(
            AuthorityIndex(load(args.cache), 2026),
            PrecedentIndex(load_cases(args.precedents), 2026),
            LocalSelector(args.directory),
        )
    )
