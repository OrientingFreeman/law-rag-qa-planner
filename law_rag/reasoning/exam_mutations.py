"""Metamorphic checks of rule judgments. No answers, model scores or held-out texts."""

from collections import Counter
from dataclasses import dataclass
import re
from .exam_claims import ROLES


@dataclass(frozen=True)
class Change:
    kind: str
    text: str
    expectation: str


ACTORS = {
    "검사": "변호인",
    "변호인": "검사",
    "피의자": "피고인",
    "피고인": "피의자",
    "법원": "검사",
    "사법경찰관": "변호인",
    "재판장": "고소인",
}
EQUIV = (
    ("하여야 한다", "해야 한다"),
    ("할 수 없다", "하는 것은 허용되지 않는다"),
    ("하지 아니한다", "하지 않는다"),
    ("할 수 있다", "하는 것이 허용된다"),
    ("할 의무가 없다", "하지 않아도 된다"),
    ("인 때에는", "인 경우에는"),
)
NEGATE = (
    ("할 수 있다", "할 수 없다"),
    ("하여야 한다", "할 의무가 없다"),
    ("해야 한다", "하지 않아도 된다"),
    ("인정된다", "인정되지 않는다"),
    ("해당한다", "해당하지 않는다"),
    ("된다", "되지 않는다"),
)
ALTERNATE = {
    "공판기일": "공판준비기일",
    "항소심": "상고심",
    "상고심": "항소심",
    "구속영장": "체포영장",
    "구속": "보석",
    "신문": "감정",
    "증거능력": "증명력",
    "공소취소": "공소장변경",
}


def variants(claim):
    """A changed actor need not reverse a rule. An unchanged proof needs review."""
    text = claim.strip().removesuffix(".")
    if not text:
        return
    if " " in text:
        yield Change("spacing", text.replace(" ", "  ") + ".", "same")
    for a, b in EQUIV:
        if text.endswith(a):
            yield Change("paraphrase", text[: -len(a)] + b + ".", "same")
            break
    if m := re.fullmatch(rf"({ROLES})(은|는|이|가) (.+)", text):
        name, p, body = m.groups()
        last = (ord(name[-1]) - 0xAC00) % 28
        q = ("이" if last else "가") if p in "은는" else ("은" if last else "는")
        yield Change("particle", name + q + " " + body + ".", "same")
        if name in ACTORS:
            other = ACTORS[name]
            yield Change(
                "actor",
                other + ("은" if (ord(other[-1]) - 0xAC00) % 28 else "는") + " " + body + ".",
                "review",
            )
        if front := re.fullmatch(r"([^,.]+(?:경우에는|때에는)) (.+)", body):
            yield Change("order", front[1] + " " + name + p + " " + front[2] + ".", "review")
    for a, b in NEGATE:
        if text.endswith((a, b)):
            x, y = (a, b) if text.endswith(a) else (b, a)
            yield Change("negation", text[: -len(x)] + y + ".", "opposite")
            break
    if m := re.search(r"(?<!\d)\d+(?=\s*(?:일|시간|개월|년|주일|명|심))", text):
        yield Change(
            "quantity", text[: m.start()] + str(int(m[0]) + 1) + text[m.end() :] + ".", "review"
        )
    for word, replacement in ALTERNATE.items():
        if word in text:
            yield Change("procedure", text.replace(word, replacement, 1) + ".", "review")
            break
    if re.search(r"\.\s*(?:다만|단,)", text):
        yield Change("omit_proviso", re.split(r"\.\s*(?:다만|단,)", text)[0] + ".", "review")
    yield Change("add_condition", "이의가 있는 경우에만 " + text + ".", "review")
    yield Change("absolute", "예외 없이 항상 " + text + ".", "review")


def probe(claim, expected, evaluate):
    if type(expected) is not bool:
        raise ValueError("reference judgment required")
    counts = Counter()
    for variant in variants(claim):
        v = evaluate(variant.text)
        if v is not None and type(v) is not bool:
            raise ValueError("invalid judgment")
        result = "abstained" if v is None else "retained" if v == expected else "reversed"
        counts[(variant.kind, variant.expectation, result)] += 1
    return counts


def summarize(counts):
    out = {}
    for (kind, expectation, outcome), n in sorted(counts.items()):
        row = out.setdefault(
            kind, dict(expectation=expectation, retained=0, reversed=0, abstained=0)
        )
        row[outcome] += n
    return out
