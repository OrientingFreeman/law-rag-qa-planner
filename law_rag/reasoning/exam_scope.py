"""Restrict contradiction to aligned, complete predicates and exact numeric definitions."""

from dataclasses import dataclass
import re
from .exam_auto import normal
from .exam_entailment import relation, YES, NO

ENDINGS = {
    "허용": ("할수있다", "할수있는것이다"),
    "금지": ("할수없다", "해서는안된다", "해서는아니된다", "하지못한다"),
    "의무": ("해야한다", "할의무가있다"),
    "의무없음": ("할의무가없다", "하지않아도된다"),
    "be+": ("된다",),
    "exist+": ("있다",),
    "do+": ("한다",),
    "is+": ("이다",),
    "be-": ("되지않는다",),
    "exist-": ("없다",),
    "do-": ("하지않는다",),
    "is-": ("이아니다",),
}
SUFFIXES = sorted(
    ((v, k) for k, values in ENDINGS.items() for v in values), key=lambda item: -len(item[0])
)
DURATION = re.compile(r"(.{4,}(?:기간|기한)(?:은|는))([0-9]+)(일|개월|년|시간)이다")
UNRESOLVED = re.compile(
    "전항|전조|위의|다음각|각호|이경우|본문|단서|다음과|그때|다음의|준용|[①-⑳.?!]"
)


@dataclass(frozen=True)
class Shape:
    root: str
    effect: str
    duration: int | None = None


def shape(text):
    s = normal(text)
    if len(s) < 10 or UNRESOLVED.search(s):
        return None
    if m := DURATION.fullmatch(s):
        return Shape(m[1] + m[3], "duration", int(m[2]))
    for end, mode in SUFFIXES:
        if s.endswith(end) and len(s) - len(end) >= 5:
            return Shape(s[: -len(end)], mode)
    return Shape(s, "literal")


def comparison(a, b):
    if not a or not b or a.root != b.root:
        return None
    if a.effect == b.effect:
        return a.duration == b.duration
    if a.effect[:-1] == b.effect[:-1] and {a.effect[-1], b.effect[-1]} == {"+", "-"}:
        return False
    if a.effect not in ("허용", "의무", "금지", "의무없음") or b.effect not in (
        "허용",
        "의무",
        "금지",
        "의무없음",
    ):
        return None
    return {YES: True, NO: False}.get(relation(a.effect, b.effect))


@dataclass(frozen=True)
class Branch:
    guard: str
    effect: Shape


def branches(source):
    """Accept explicit, nested same-subject provisos only. Do not guess elliptical effects."""
    parts = re.split(r"[.]\s*다만[,，]?\s*", source.strip().rstrip("."))
    if not 2 <= len(parts) <= 3:
        return ()
    base = shape(parts[0])
    if not base or base.effect in ("literal", "duration"):
        return ()
    result = [Branch("", base)]
    for p in parts[1:]:
        m = re.fullmatch(r"(.{2,}?)(?:경우에는|때에는)(.+)", normal(p))
        if not m or re.search("또는|아니면|다만|제외|그밖|전항", m[1]):
            return ()
        # A proviso lifting a duty does not create a prohibition. Do not infer
        # the opposite of an unrestricted permission from an elliptical clause.
        previous = result[-1].effect
        if m[2] in ("그러하지아니하다", "그러하지않다") and previous.effect == "의무":
            effect = Shape(previous.root, "의무없음")
        else:
            effect = shape(m[2])
        if (
            not effect
            or effect.root != base.root
            or comparison(result[-1].effect, effect) is not False
        ):
            return ()
        result.append(Branch(m[1], effect))
    return tuple(result)


def apply_branches(rules, facts, claim):
    """Missing facts block application, including when the outer rule is known."""
    if not rules or not claim:
        return None
    current = rules[0].effect
    for branch in rules[1:]:
        holds = facts.get(branch.guard)
        if type(holds) is not bool:
            return None
        if not holds:
            break
        current = branch.effect
    return comparison(current, claim)


def scoped_exception(rules, claim):
    if not rules:
        return None
    s = normal(claim)
    prefix, *tail = re.split("경우에는|때에는", s)
    # An explicit conditional claim may supply a guard, never its absence.
    if len(tail) == 1 and prefix == rules[1].guard:
        return apply_branches(rules, {prefix: True}, shape(tail[0]))
    if len(rules) == 2 and re.search("언제나|항상|예외없이", s):
        target = shape(re.sub("언제나|항상|예외없이", "", s))
        if (
            target
            and comparison(rules[0].effect, target) is True
            and comparison(rules[1].effect, target) is False
        ):
            return False
    return None
