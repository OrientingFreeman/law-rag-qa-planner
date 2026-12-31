"""241. Resolve nested statutory exceptions using explicit applicability findings."""

from dataclasses import dataclass
from .compound_signed import Support, decide
from .compound_tree import Formula
from .logic_tree import Node


@dataclass(frozen=True)
class Provision:
    value: bool
    sources: tuple
    condition: Node
    exceptions: tuple = ()

    def __post_init__(self):
        if type(self.value) != bool or not self.sources:
            raise ValueError("missing provision")


def resolve(fact, scope, root, proofs):
    def visit(rule, depth):
        if depth > 8:
            raise ValueError("too many exception levels")
        check = decide(Formula(rule.condition), scope, proofs)
        if check is None:
            return
        cites = set(rule.sources)
        for item in check["trace"].values():
            cites.update(item["evidence"])
        if not check["truth"]:
            return (False, None, cites)
        overrides = set()
        for sub in rule.exceptions:
            child = visit(sub, depth + 1)
            if child is None:
                return
            active, value, refs = child
            cites.update(refs)
            if active:
                overrides.add(value)
        if len(overrides) > 1:
            return
        return (True, overrides.pop() if overrides else rule.value, cites)

    resolved = visit(root, 0)
    if resolved and resolved[0]:
        return Support(fact, resolved[1], tuple(sorted(resolved[2])), scope)
