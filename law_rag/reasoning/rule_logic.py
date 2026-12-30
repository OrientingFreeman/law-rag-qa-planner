"""Three-valued guard trees for explicit rules. No closed-world negation."""

from dataclasses import dataclass
import re

from .exam_modality import OPPOSE, predicate, standard

MARK = re.compile("경우에는|때에는|경우에만|때에만")
CONNECT = re.compile("그리고|또는|및")
EXISTS = re.compile(r"([가-힣]{2,16})[이가](있는|없는|있고|없고|있거나|없거나)")
PROVISO = re.compile(r"[.]\s*(?:다만[,，]?|단[,，])\s*")


@dataclass(frozen=True)
class Term:
    op: str
    args: tuple

    def atoms(self):
        if self.op == "fact":
            return {self.args[0]}
        return set().union(*(x.atoms() for x in self.args))

    def evaluate(self, facts):
        if self.op == "fact":
            value = facts.get(self.args[0])
            if value is not None and type(value) is not bool:
                raise ValueError("expected bool or unknown")
            return value
        values = [a.evaluate(facts) for a in self.args]
        if self.op == "not" and len(values) == 1:
            return None if values[0] is None else not values[0]
        if self.op not in ("and", "or") or not values:
            raise ValueError("invalid connective")
        decisive = self.op == "or"
        if decisive in values:
            return decisive
        return None if None in values else not decisive


def guard(text):
    """Parse only coordinated, explicit existence tests. Keep other clauses indivisible."""
    s = standard(text)
    if not s:
        raise ValueError("missing condition")
    parts = re.split(r"(?<=있고)|(?<=없고)|(?<=있거나)|(?<=없거나)", s)
    nodes = []
    ops = set()
    for i, part in enumerate(parts):
        m = EXISTS.fullmatch(part)
        if not m or CONNECT.search(m[1]):
            if len(parts) > 1:
                raise ValueError("ambiguous condition")
            return Term("fact", ("clause:" + s,))
        atom = Term("fact", (m[1],))
        nodes.append(Term("not", (atom,)) if m[2].startswith("없") else atom)
        if i < len(parts) - 1:
            ops.add("and" if part.endswith("고") else "or")
    if len(ops) > 1:
        raise ValueError("unscoped mixed condition")
    return Term(ops.pop(), tuple(nodes)) if ops else nodes[0]


@dataclass(frozen=True)
class Clause:
    condition: Term | None
    mode: str
    necessary: bool = False


@dataclass(frozen=True)
class Rule:
    action: str
    levels: tuple[Clause, ...]

    def apply(self, facts):
        """A proviso can only override an applicable parent, in order."""
        mode = None
        for level in self.levels:
            met = level.condition.evaluate(facts) if level.condition else True
            if level.necessary:
                # Only-if does not license the forward inference.
                return "금지" if met is False and level.mode == "허용" else None
            if met is None:
                return None
            if not met:
                break
            mode = level.mode
        return mode

    def atoms(self):
        return sorted(set().union(*(c.condition.atoms() for c in self.levels if c.condition)))


def parse(text):
    """Compile complete effects, never a fragment of an unresolved proviso."""
    parts = PROVISO.split(text.strip().rstrip("."))
    if len(parts) > 3:
        raise ValueError("unsupported depth")
    levels = []
    root = None
    for i, part in enumerate(parts):
        s = standard(part)
        if re.search(
            r"다만|제외|불구하고|그러나|[.?!]|한하여|경우에도|때에도|아니면|없는한|한해서|라면", s
        ):
            raise ValueError("unresolved limit")
        marks = list(MARK.finditer(s))
        condition = None
        necessary = False
        if len(marks) == 1:
            m = marks[0]
            necessary = m[0].endswith("만")
            if necessary and len(parts) > 1:
                raise ValueError("ambiguous only-if")
            prefix, s = s[: m.start()], s[m.end() :]
            # A leading topic may govern the effect. Keep it in the condition
            # as an opaque string, never promote it to a free-standing fact.
            condition = guard(prefix)
        elif marks or i:
            raise ValueError("unresolved guard")
        p = predicate(s)
        mode = p.mode
        body = p.body
        if i and s in ("그러하지아니하다", "그러하지않다") and levels[-1].mode == "의무":
            mode, body = "의무없음", root
        if not mode or (i and (body != root or OPPOSE[levels[-1].mode] != mode)):
            raise ValueError("incomplete or unrelated effect")
        root = body
        levels.append(Clause(condition, mode, necessary))
    return Rule(root, tuple(levels))
