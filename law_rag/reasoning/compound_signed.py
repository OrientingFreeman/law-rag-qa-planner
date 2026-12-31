"""240. Evidence for an explicit negative and a missing fact are different."""

from dataclasses import dataclass
from .compound_tree import Formula, negate, leaves
from .exam_live import digest


def complement(n):
    return n.parts[0] if n.op == "not" else negate(n)


def direction(rule):
    if rule.direction == "only_if":
        return rule.result, rule.guard
    if rule.direction == "if":
        return rule.guard, rule.result
    raise ValueError("not an implication")


def implication(rule, wanted, *, closed=False):
    # Use classical contraposition only for explicitly closed, non-defeasible rules.
    a, b = direction(rule)
    x, y = direction(wanted)
    if (a, b) == (x, y):
        return "direct"
    if closed and (x, y) == (complement(b), complement(a)):
        return "contraposition"


@dataclass(frozen=True)
class Support:
    fact: str
    value: bool
    evidence: tuple
    scope: str

    def __post_init__(self):
        if type(self.value) != bool or not self.evidence or not self.fact or not self.scope:
            raise ValueError("unbound literal")


def decide(formula, scope, proofs):
    """All leaves require unopposed proofs in the same scenario, even for OR."""
    needed = set(leaves(formula.result))
    if formula.guard:
        needed.update(leaves(formula.guard))
    values = {}
    trace = {}
    for key in sorted(needed):
        selected = [p for p in proofs if p.fact == key and p.scope == scope]
        signs = {p.value for p in selected}
        if len(signs) != 1:
            return
        values[key] = signs.pop()
        trace[key] = dict(
            value=values[key], evidence=sorted({x for p in selected for x in p.evidence})
        )
    if formula.direction == "only_if":
        return
    if formula.guard and formula.guard.evaluate(values) is not True:
        return
    return dict(
        truth=formula.result.evaluate(values),
        scope=scope,
        formula=formula.fingerprint(),
        trace=trace,
    )
