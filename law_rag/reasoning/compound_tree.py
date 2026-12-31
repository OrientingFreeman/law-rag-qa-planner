"""239. Source-independent logical forms for a single proposition."""

from dataclasses import dataclass, asdict
import re
from .logic_tree import Node, split_outer, clean
from .exam_live import digest

OPS = re.compile(r"그리고|또는|및")
CONDITION = re.compile("경우에만|경우에는|인경우|때에만|때에는|라면|다면")


def atom(name):
    if not name:
        raise ValueError("missing proposition")
    return Node("atom", text=name)


def negate(x):
    return Node("not", (x,))


def both(*xs):
    return Node("and", xs)


def either(*xs):
    return Node("or", xs)


def leaves(node):
    if node.op == "atom":
        if not node.text or node.parts:
            raise ValueError("bad atom")
        yield node.text
        return
    if node.op not in ("and", "or", "not") or (
        len(node.parts) != 1 if node.op == "not" else len(node.parts) < 2
    ):
        raise ValueError("bad connective")
    for child in node.parts:
        yield from leaves(child)


def expression(s, depth=0):
    if not s or len(s) > 1800 or depth > 10:
        raise ValueError("bad formula")
    joins = split_outer(s, OPS)
    if joins:
        pieces = []
        a = 0
        for m in joins:
            pieces.append(s[a : m.start()])
            a = m.end()
        pieces.append(s[a:])
        # Shared predicates (actor or actor, etc.) need an explicit domain expansion.
        if any(not x.endswith(("다", ")")) for x in pieces):
            raise ValueError("shared scope")
        ops = {"or" if m[0] == "또는" else "and" for m in joins}
        if len(ops) != 1:
            raise ValueError("scope needs grouping")
        return Node(ops.pop(), tuple(expression(x, depth + 1) for x in pieces))
    for prefix in ("아니다(", "("):
        if s.startswith(prefix) and s.endswith(")"):
            result = expression(s[len(prefix) : -1], depth + 1)
            return negate(result) if prefix != "(" else result
    if not s.endswith("다"):
        raise ValueError("incomplete atom")
    return atom(s)


@dataclass(frozen=True)
class Formula:
    result: Node
    guard: Node | None = None
    direction: str = "assert"

    def __post_init__(self):
        if self.direction not in ("assert", "if", "only_if") or (self.guard is None) != (
            self.direction == "assert"
        ):
            raise ValueError("missing rule direction")
        list(leaves(self.result))
        if self.guard:
            list(leaves(self.guard))

    def fingerprint(self):
        return digest(asdict(self))


def parse(text):
    s = clean(text)
    if not s or len(s) > 1800:
        raise ValueError("invalid sentence")
    marks = split_outer(s, CONDITION)
    if not marks:
        return Formula(expression(s))
    if len(marks) != 1:
        raise ValueError("nested or ambiguous condition")
    m = marks[0]
    return Formula(
        expression(s[m.end() :].lstrip(",")),
        atom(s[: m.start()]),
        "only_if" if m[0].endswith("만") else "if",
    )
