"""Bounded connective grammar. Never infer a missing conjunct from its sibling."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Node:
    op: str
    parts: tuple = ()
    text: str = ""

    def evaluate(self, facts):
        if self.op == "atom":
            value = facts.get(self.text)
            if value is not None and type(value) is not bool:
                raise ValueError("non-Boolean fact")
            return value
        values = [p.evaluate(facts) for p in self.parts]
        if not values or None in values:
            return None
        if self.op == "not":
            return not values[0]
        if self.op == "and":
            return all(values)
        if self.op == "or":
            return any(values)
        # A rule is never true by default just because its antecedent failed.


def clean(text):
    return re.sub(r"\s+", "", text).rstrip(".。").replace("ㆍ", "·")


def split_outer(s, pattern):
    """Only split outside balanced quotations and groups."""
    bound = {"(": ")", "‘": "’", "“": "”", "「": "」", "[": "]"}
    stack = []
    matches = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch in bound:
            stack.append(bound[ch])
        elif ch in bound.values():
            if not stack or stack.pop() != ch:
                raise ValueError("unbalanced delimiters")
        elif not stack and (m := pattern.match(s, i)):
            matches.append(m)
            i = m.end()
            continue
        i += 1
    if stack:
        raise ValueError("open group")
    return matches


JOIN = re.compile(r"그리고|또한|또는|및")
PRED = re.compile(r"있거나|없거나|있고|없고|하였거나|하였고")
BOUNDARY = re.compile(
    r"경우에만|경우에는|경우에도|경우에(?=,)|경우,|때에만|때에는|때에도|때,|(?<=하)면|(?<=되)면|다면"
)
ENDS = re.compile(r"(?:있다|없다|한다|않는다|된다|이다|아니다|받는다|진다|하다|친다|생긴다)$")


def atom(s, depth=0):
    if depth > 8:
        raise ValueError("nested negation")
    if s.startswith("아니다(") and s.endswith(")"):
        return Node("not", (expression(s[4:-1], depth + 1),))
    for suffix, positive in (
        ("없다", "있다"),
        ("없는", "있는"),
        ("하지않는다", "한다"),
        ("되지않는다", "된다"),
    ):
        if s.endswith(suffix) and len(s) > len(suffix):
            return Node("not", (Node("atom", text=s[: -len(suffix)] + positive),))
    return Node("atom", text=s)


def expression(s, depth=0, *, guard=False):
    if depth > 8 or not s or len(s) > 1000:
        raise ValueError("empty or deep expression")
    joins = split_outer(s, JOIN)
    if joins:
        parts = []
        pos = 0
        for m in joins:
            parts.append(s[pos : m.start()])
            pos = m.end()
        parts.append(s[pos:])
        # A nominal list has shared scope, not independent propositions.
        if all(p.endswith(("다", ")")) for p in parts):
            ops = {"or" if m[0] == "또는" else "and" for m in joins}
            if len(ops) != 1:
                raise ValueError("mixed operators require parentheses")
            return Node(ops.pop(), tuple(expression(p, depth + 1, guard=guard) for p in parts))
        if any(not p for p in parts) or any(p.endswith("다") for p in parts[:-1]):
            raise ValueError("partial coordination")
    if s.startswith("(") and s.endswith(")") and not joins:
        return expression(s[1:-1], depth + 1, guard=guard)
    if guard and (links := split_outer(s, PRED)):
        if len(links) != 1:
            raise ValueError("unscoped coordination")
        m = links[0]
        lhs = s[: m.start()]
        rhs = s[m.end() :]
        if not lhs or not rhs or not rhs.endswith(("있는", "없는", "한", "된", "하였을")):
            raise ValueError("ambiguous predicate")
        ending = {"있": "있는", "없": "없는", "하": "하였을"}[m[0][0]]
        return Node(
            "or" if m[0].endswith("거나") else "and",
            (atom(lhs + ending), expression(rhs, depth + 1, guard=True)),
        )
    return atom(s, depth)


def clause(s, depth=0):
    if (
        depth > 6
        or not s
        or len(s) > 1000
        or re.search(r"[.;]|다만|준용|전항|전조|각호|없는한|불구하고", s)
    ):
        raise ValueError("unsupported rule")
    marks = split_outer(s, BOUNDARY)
    if marks:
        m = marks[0]
        lhs = s[: m.start()]
        rhs = s[m.end() :].removeprefix(",")
        if not lhs or not rhs or lhs.endswith(("의", "는경우")):
            raise ValueError("missing argument")
        op = "only_if" if m[0].endswith("만") else ("even_if" if m[0].endswith("도") else "if")
        # Keep the original inflection: no free interchange of tenses.
        return Node(op, (expression(lhs, guard=True), clause(rhs, depth + 1)), m[0].rstrip(","))
    if (
        not s.endswith("다")
        or not ENDS.search(s[-7:])
        or re.search("경우에|때에|한하여|더라도|아니면", s)
    ):
        raise ValueError("unrecognized ending or guard")
    return expression(s)


def parse_tree(text):
    try:
        return clause(clean(text))
    except (ValueError, RecursionError):
        return None
