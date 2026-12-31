"""Nested exceptions only within an explicit parent. Exclusion supplies no opposite."""

from dataclasses import dataclass
import re
from .logic_tree import Node, clean, parse_tree, split_outer, expression


@dataclass(frozen=True)
class Scope:
    base: Node
    exceptions: tuple = ()

    def applicable(self, facts):
        """Return the operative clause, or None where a legal effect remains open."""
        effect = self.base
        while effect.op == "if":
            condition, effect = effect.parts
            if condition.evaluate(facts) is not True:
                return
        if effect.op not in ("atom", "not"):
            return
        for condition, replacement in self.exceptions:
            value = condition.evaluate(facts)
            if value is None:
                return
            if value is False:
                break
            effect = replacement
        return effect


SEPARATOR = re.compile(r"[.。](?:다만|단,)(?:,)?")
GUARD = re.compile(r"경우에는|때에는")
EXCLUSION = {
    "그러하지아니하다",
    "그러하지않는다",
    "예외로한다",
    "적용하지아니한다",
    "적용하지않는다",
}


def scoped(text):
    raw = clean(text)
    if not raw or len(raw) > 1000:
        return
    try:
        marks = split_outer(raw, SEPARATOR)
        if len(marks) > 2:
            return
        first = raw[: marks[0].start()] if marks else raw
        if m := re.fullmatch(r"((?:다른)?특별한사정이)없는한,?(.+)", first):
            result = parse_tree(m[2])
            if not result:
                return
            base = Node("if", (expression(m[1] + "없는"), result), "없는한")
        else:
            base = parse_tree(first)
        if not base:
            return
        exceptions = []
        for i, m in enumerate(marks):
            part = raw[m.end() : marks[i + 1].start() if i + 1 < len(marks) else None]
            if i == 1:
                # Two successive provisos need an explicit nesting marker.
                if not part.startswith("그경우에도"):
                    return
                part = part[len("그경우에도") :].removeprefix(",")
            boundaries = split_outer(part, GUARD)
            if len(boundaries) != 1:
                return
            mark = boundaries[0]
            cond = part[: mark.start()]
            if not cond or re.search("전항|제외|준용|때에|경우|아니면|없는한", cond):
                return
            guard = expression(cond, guard=True)
            rest = part[mark.end() :].removeprefix(",")
            replacement = None
            if rest not in EXCLUSION:
                replacement = parse_tree(rest)
                if not replacement or replacement.op not in ("atom", "not"):
                    return
            exceptions.append((guard, replacement))
        return Scope(base, tuple(exceptions))
    except (ValueError, RecursionError):
        return


def explicit_application(rule, target):
    """Match explicit assumptions, including negative ones, to all relevant provisos."""
    if not rule.exceptions or target.exceptions or target.base.op != "if":
        return
    facts = {}
    node = target.base
    while node.op == "if":
        guard, node = node.parts
        for literal in guard.parts if guard.op == "and" else [guard]:
            value = literal.op != "not"
            term = literal if value else literal.parts[0]
            if term.op != "atom" or not re.fullmatch("[가-힣]+[이가]있는", term.text):
                return
            if term.text in facts:
                return
            facts[term.text] = value

    # Every stated assumption must actually be consulted by the source rule.
    class Used(dict):
        def get(self, key, default=None):
            used.add(key)
            return super().get(key, default)

    used = set()
    effect = rule.applicable(Used(facts))
    if effect == node and set(facts) == used:
        return facts
