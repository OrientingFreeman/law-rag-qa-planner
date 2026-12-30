"""Closed grammar for complete authorities. Unknown antecedents never count as false."""

from dataclasses import asdict, dataclass
import re
from .inference_language import Literal, literal, prerequisite
from .exam_live import digest
from .exam_modality import standard


@dataclass(frozen=True)
class Clause:
    premises: tuple[Literal, ...]
    effect: Literal
    direction: str

    def signature(self):
        return digest(asdict(self))


@dataclass(frozen=True)
class Rule:
    key: str
    binding: str
    branches: tuple[Clause, ...]

    def verify(self, unit, day):
        if self != compile_rule(unit, day):
            raise ValueError("unbound rule")
        return unit.trace()


MARK = re.compile(r"경우에만|때에만|경우에는|때에는|경우에|경우|때에")


def clause(s):
    # These alternative connectors must preserve the implication direction.
    if m := re.fullmatch(r"([가-힣]{2,24}[이가])(있|없)(으면|어야만)(.+)", s):
        fact = literal(m[1] + m[2] + "다")
        goal = literal(m[4])
        if fact and goal:
            return Clause((fact,), goal, "necessary" if m[3] == "어야만" else "sufficient")
        return
    marks = list(MARK.finditer(s))
    if not marks:
        if atom := literal(s):
            return Clause((), atom, "asserted")
        return
    if len(marks) != 1:
        return
    m = marks[0]
    if not (goal := literal(s[m.end() :])):
        return
    terms = re.split(r"이고또한|동시에", s[: m.start()])
    if len(terms) > 1:
        return
    # Only independently predicated conjuncts can form a premise set.
    left = re.split(r"있고|없고", terms[0])
    if len(left) > 2:
        return
    facts = []
    if len(left) == 2:
        if not left[0].endswith(("이", "가", "은", "는")):
            return
        facts.append(literal(left[0] + terms[0][len(left[0])] + "다"))
    facts.append(prerequisite(left[-1]))
    if not all(facts) or any(v.opposite() in facts for v in facts):
        return
    return Clause(tuple(facts), goal, "necessary" if m[0].endswith("만") else "sufficient")


def parse(text):
    s = standard(text)
    if re.search(
        r"각호|전조|전항|준용|다음각|특별한사정|불구하고|[①-⑳]|그경우|아니면|경우라도|경우에도|때에도",
        s,
    ):
        return ()
    parts = re.split(r"[.](?:다만|단(?=.{2,}(?:경우|때)))", s)
    if len(parts) > 3 or any("." in p for p in parts):
        return ()
    branches = []
    for part in parts:
        if not (b := clause(part)):
            return ()
        if branches and (
            b.direction != "sufficient"
            or b.effect != branches[-1].effect.opposite()
            or branches[0].direction == "necessary"
        ):
            return ()
        branches.append(b)
    return tuple(branches)


def compile_rule(unit, day):
    if (
        unit.kind not in ("statute", "holding")
        or not unit.eligible
        or not unit.day
        or unit.day > day
    ):
        return
    if branches := parse(unit.text):
        return Rule(unit.key, digest(unit.trace()), branches)
