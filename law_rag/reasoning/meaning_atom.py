"""Interpret the terminal assertion separately from all its qualifications."""

from dataclasses import dataclass
import re
from .extract_schema import span
from .logic_tree import clean

# Families are deliberately disjoint. 'Not required' never proves 'forbidden'.
FORMS = {
    "permission": (
        ("할수있다", "하는것이허용된다"),
        ("할수없다", "하는것이허용되지않는다", "하여서는아니된다"),
    ),
    "duty": (
        ("하여야한다", "해야한다", "할의무가있다"),
        ("할의무가없다", "해야하는것은아니다", "하여야하는것은아니다"),
    ),
    "need": (("할필요가있다",), ("할필요가없다",)),
    "allowed": (("허용된다",), ("허용되지않는다", "허용되지아니한다")),
    "application": (("적용된다",), ("적용되지않는다", "적용되지아니한다")),
    "definition": (("의미한다", "말한다"), ("의미하지않는다",)),
    "membership": (("해당한다",), ("해당하지않는다", "해당되지않는다", "해당하지아니한다")),
    "recognition": (("인정된다",), ("인정되지않는다", "인정되지아니한다")),
    "force": (("효력이있다",), ("효력이없다",)),
    "admissible": (("증거능력이있다",), ("증거능력이없다",)),
    "possible": (("될수있다",), ("될수없다",)),
    "valid": (("유효하다",), ("무효이다", "무효다")),
    "lawful": (("적법하다", "위법하지않다"), ("위법하다", "위법이다")),
    "violation": (("반한다", "위배된다"), ("반하지않는다", "위배되지않는다")),
}
ENDINGS = sorted(
    (
        (suffix, family, idx == 0)
        for family, variants in FORMS.items()
        for idx, side in enumerate(variants)
        for suffix in side
    ),
    key=lambda t: -len(t[0]),
)


@dataclass(frozen=True)
class Atom:
    family: str
    positive: bool
    stem: str
    ending: object


def terminal(text):
    if not isinstance(text, str) or not text.strip():
        return
    s = clean(text)
    indices = [i for i, c in enumerate(text) if not c.isspace()][: len(s)]
    for suffix, family, sign in ENDINGS:
        if not s.endswith(suffix):
            continue
        stem = s[: -len(suffix)]
        if not stem or re.search("아니|않|못|말아|없지|아닌", stem[-3:]):
            return
        return Atom(family, sign, stem, span(text, indices[-len(suffix)], indices[-1] + 1))
