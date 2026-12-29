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
