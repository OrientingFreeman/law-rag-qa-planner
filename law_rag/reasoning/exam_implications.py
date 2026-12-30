"""Directional implications over complete, signed predicates. No closed-world assumptions."""

from dataclasses import dataclass
import re
from .exam_fact_bindings import predicate as inflect, atom
from .exam_modality import standard, predicate
from .exam_live import digest


@dataclass(frozen=True, order=True)
class Literal:
    name: str
    positive: bool = True

    def opposite(self):
        return Literal(self.name, not self.positive)


@dataclass(frozen=True)
class Rule:
    # A conjunction on the left entails a disjunction on the right.
    left: frozenset
    right: frozenset

    def __post_init__(self):
        if (
            not self.left
            or not self.right
            or any(x.opposite() in side for side in (self.left, self.right) for x in side)
            or self.left & self.right
        ):
            raise ValueError("empty, trivial or contradictory implication")

    def contrapositive(self):
        return Rule(
            frozenset(x.opposite() for x in self.right), frozenset(x.opposite() for x in self.left)
        )

    def entails(self, claim):
        return any(
            a.left <= claim.left and a.right <= claim.right for a in (self, self.contrapositive())
        )

    def apply(self, facts):
        # With an OR conclusion only a single remaining alternative can be derived.
        if not self.left <= facts or any(x.opposite() in facts for x in facts):
            return None
        remaining = [x for x in self.right if x.opposite() not in facts]
        return remaining[0] if len(remaining) == 1 else None


def literal(t):
    p = predicate(t)
    if p.mode:
        name = "permission" if p.mode in {"허용", "금지"} else "duty"
        return Literal(digest([p.body, name]), p.mode in {"허용", "의무"})
    if not re.fullmatch(
        r"[가-힣0-9·]{3,}(?:없다|있다|한다|하지않는다|이다|이아니다|하였다|되었다)", p.body
    ):
        return None
    body, neg = atom(p.body)
    return Literal(digest([body, "fact"]), not neg)


def implications(text):
    """Parse independent full guards. Reject shared ellipsis and mixed connectives."""
    s = standard(text)
    if re.search(
        r"다만|전항|준용|제외|불구하고|\.아니|[.?!]|특별한|각호|거나|및|하지않을수|항상|아니면|예외|제\d+조",
        s,
    ):
        return ()
    m = re.fullmatch(r"(.+?)(경우에는|때에는|경우에만|때에만)(.+)", s)
    if not m or re.search(r"경우|때에|한하여|또는|그리고", m[3]):
        return ()
    necessity = m[2].endswith("만")
    outcome = literal(m[3])
    if not outcome:
        return ()
    guards = m[1]
    if "그리고" in guards and "또는" in guards:
        return ()
    parts = re.split(r"그리고|또는", guards)
    if len(parts) > 3:
        return ()
    terms = []
    for part in parts:
        # The first clause can retain its own '경우'. The second must have its own subject.
        part = part.removesuffix("경우")
        if not re.fullmatch(r"[가-힣]{2,}(?:가|이|은|는)[가-힣0-9·]+", part):
            return ()
        term = inflect(part)
        if not term or not (x := literal(term)):
            return ()
        terms.append(x)
    if len(set(terms)) != len(parts):
        return ()
    group = frozenset(terms)
    single = frozenset([outcome])
    if any(x.opposite() in group for x in group) or outcome in group or outcome.opposite() in group:
        return ()
    # (A or B) -> C splits into A -> C and B -> C.  C -> (A or B) must stay intact.
    split = ("또는" in guards) != necessity
    groups = [frozenset([x]) for x in terms] if split else [group]
    return tuple(Rule(single, g) if necessity else Rule(g, single) for g in groups)


def follows(premise, claim):
    source = implications(premise)
    target = implications(claim)
    return bool(source and target and all(any(a.entails(b) for a in source) for b in target))
