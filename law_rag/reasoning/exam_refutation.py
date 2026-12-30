"""Separate counterevidence from differences which merely require review."""

from dataclasses import dataclass
import re
from .exam_readings import reading
from .exam_elements import elements
from .exam_modality import predicate, standard
from .exam_scope import branches, scoped_exception
from .exam_contradictions import closed_actor, compare_rule
from .exam_live import digest

AXES = {
    "actors": "actor",
    "objects": "object",
    "timing": "time",
    "quantities": "quantity",
    "positive": "condition",
    "negative": "condition",
    "references": "authority",
    "restrictions": "scope",
    "exceptions": "exception",
    "procedure": "procedure",
    "mode": "effect",
    "actions": "conduct",
}
SCALES = (
    ("엄격한증명을요한다", "엄격한증명까지는요하지않는다"),
    ("엄격한증명을요한다", "엄격한증명을요하지않는다"),
    ("증거능력이인정된다", "증거능력이인정되지않는다"),
    ("효력이있다", "효력이없다"),
    ("유효하다", "무효이다"),
    ("에해당한다", "에해당하지않는다"),
    ("에위배된다", "에위배되지않는다"),
    ("허용된다", "허용되지않는다"),
)
RISK = re.compile(
    r"위와같이|전항|다음각|전조|준용|각호|다만|그러나|주장|이경우|경우에만|에불구하고|판시한사례|따옴표|[?①-⑳]"
)


@dataclass(frozen=True)
class Assessment:
    value: bool | None
    basis: str
    differences: tuple
    binding: str


def assess(premise, claim):
    frame = elements(premise)
    delta = frame.differences(elements(claim))
    changes = tuple(sorted({v for k, v in AXES.items() if delta.get(k, "same") != "same"}))

    def answer(value=None, basis="unresolved"):
        return Assessment(value, basis, changes, digest([premise, claim, basis, value]))

    if not premise.strip() or not claim.strip():
        return answer()
    left, right = standard(premise), standard(claim)
    if len(left) < 9 or len(right) < 9:
        return answer()
    if rs := branches(premise):
        value = scoped_exception(rs, claim)
        if value is not None:
            return answer(value, "proviso")
    if RISK.search(left) or RISK.search(right):
        return answer()
    a, b = reading(premise), reading(claim)
    if a == b:
        return answer(True, "equivalent")
    if a.mode != "single" or b.mode != "single" or "." in left or "." in right:
        return answer()
    x, y = a.keys[0], b.keys[0]
    if "|" in x or "|" in y:
        if x.partition("|")[1] and x.rpartition("|")[0] == y.rpartition("|")[0]:
            t, v = x.split("|")[-1], y.split("|")[-1]
            if t == "not_" + v or v == "not_" + t:
                return answer(False, "voice_negation")
        return answer()
    for yes, no in SCALES:
        for p, q in ((yes, no), (no, yes)):
            if (
                x.endswith(p)
                and y.endswith(q)
                and len(x) - len(p) >= 5
                and x[: -len(p)] == y[: -len(q)]
            ):
                return answer(False, "opposed_effect")
    if v := closed_actor(premise, claim) or compare_rule(premise, claim):
        return answer(v[1], v[0])
    if (
        (p := predicate(x)).mode
        and (q := predicate(y)).mode
        and (value := p.compare(q)) is not None
    ):
        return answer(value, "modal")
    return answer()


def trace(source, claim):
    a = assess(source, claim)
    return dict(basis=a.basis, differences=a.differences, binding=a.binding, value=a.value)
