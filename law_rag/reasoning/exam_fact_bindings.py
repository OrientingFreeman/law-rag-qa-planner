"""Ground only complete predicates in the common facts, not in answer options."""

from dataclasses import dataclass
import re

from .exam_auto import normal
from .exam_independent import proof
from .exam_live import digest
from .exam_scope import shape, comparison

SENTENCE = re.compile(r"(?<=다)[.。](?:\s+|$)")
UNSAFE = re.compile(
    r"주장|가정|추정|여부|인지|다툼|라면|더라도|경우|다만|예외|또는|거나|인용|라고|다고|의문|[「“‘?<>]"
)
DIRECT = re.compile(
    r"([가-힣甲乙丙丁戊己庚辛壬癸0-9·]{3,100})(있다|없다|이다|한다|하였다|되었다|했다|됐다)$"
)
NEGATIVE = {"없다": "있다", "하지않는다": "한다", "이아니다": "이다"}
GUARDS = {
    "한": "하였다",
    "하는": "한다",
    "된": "되었다",
    "인": "이다",
    "있는": "있다",
    "없는": "없다",
    "아닌": "이아니다",
    "하지않는": "하지않는다",
}


@dataclass(frozen=True)
class Facts:
    values: dict
    references: dict

    def test(self, condition):
        key, negative = atom(condition)
        labels = self.values.get(key, set())
        if len(labels) != 1:
            return None
        return next(iter(labels)) != negative

    def supports(self, condition):
        key, _ = atom(condition)
        return self.references.get(key, [])


def atom(s):
    for suffix, affirm in NEGATIVE.items():
        if s.endswith(suffix):
            return s[: -len(suffix)] + affirm, True
    return s, False


def extract(passage):
    values = {}
    refs = {}
    for part in SENTENCE.split(passage.strip()):
        s = normal(part).replace("하지아니한다", "하지않는다")
        if UNSAFE.search(s) or not (
            DIRECT.fullmatch(s) or re.fullmatch("[가-힣]{3,100}(?:하지않는다|이아니다)", s)
        ):
            continue
        if s.endswith("했다"):
            s = s[:-2] + "하였다"
        elif s.endswith("됐다"):
            s = s[:-2] + "되었다"
        key, neg = atom(s)
        values.setdefault(key, set()).add(not neg)
        refs.setdefault(key, []).append(digest(part.strip()))
    return Facts(values, refs)


def predicate(guard):
    for suffix in sorted(GUARDS, key=len, reverse=True):
        if guard.endswith(suffix) and len(guard) > len(suffix) + 2:
            return guard[: -len(suffix)] + GUARDS[suffix]


def conditions(s):
    parts = re.split(r"(?:이고|하고|있고)(?=[가-힣])", s)
    # Splitting arbitrarily inflected conjunctions would drop a subject or a qualifier.
    if len(parts) != 1 or re.search("다만|또는|거나|및|예외|각호|전항|제외|따라|준용|경우|단서", s):
        return ()
    pieces = s.split("이며")
    if len(pieces) > 2 or any(len(p) < 3 for p in pieces):
        return ()
    last = predicate(pieces[-1])
    if not last:
        return ()
    return tuple([x + "이다" for x in pieces[:-1]] + [last])


def signed_effect(premise, claim):
    left, right = shape(premise), shape(claim)
    if not left or not right or left.effect == "literal" or right.effect == "literal":
        return None
    return comparison(left, right)


def apply_condition(u, facts, claim):
    text = normal(u.text)
    if re.search(r"[.。]|다만|제외|각호|전항|준용|이경우|제\d+조", text):
        return None
    m = re.fullmatch(r"(.+?)(?:경우에는|때에는)(.+)", text)
    if not m:
        return None
    required = conditions(m[1])
    if not required or not all(facts.test(x) is True for x in required):
        return None
    value = signed_effect(m[2], claim)
    if value is None:
        return None
    return dict(
        proof("bound_condition", value, [u]), facts=[h for x in required for h in facts.supports(x)]
    )
