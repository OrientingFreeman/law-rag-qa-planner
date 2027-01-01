"""375. Keep ordered condition scopes and the direction of each restriction."""

from dataclasses import dataclass
import re
from .atom378_roles import ACTOR, OBJECT, ROLE, resolve
from .match366_frame import surface
from .logic_tree import split_outer

# A local prefix is never stripped from a sentence and treated as a fact.
PREFIX = re.compile(
    rf"(?P<body>(?:{ACTOR}[이가])?(?:{OBJECT}[을를])?"
    r"(?:접수|제출|송달|신청|보고|반환|확인|검토|통지|요청|압수|공개|교부)(?:한|하지않은|하지아니한)|"
    r"필요하다고인정하는|특별한사정이있는|특별한사정이없는)"
    r"(?P<relation>경우에한하여|때에한하여|경우에만|때에만|경우에는|때에는|경우,|때,)"
)
CONNECT = re.compile(
    r"할수있으며|할수없으며|하여야하며|해야하며|할수있고|할수없고|하여야하고|해야하고"
)
END = {
    "있으며": "있다",
    "없으며": "없다",
    "하며": "한다",
    "있고": "있다",
    "없고": "없다",
    "하고": "한다",
}


@dataclass(frozen=True)
class Guard:
    condition: str
    direction: str


def prefix(raw):
    s = surface(raw)
    guards = []
    while m := PREFIX.match(s):
        if len(guards) >= 3:
            return
        relation = m["relation"]
        direction = "only_if" if relation.endswith(("한하여", "만")) else "if"
        guard = Guard(m["body"], direction)
        if guard in guards:
            return
        guards.append(guard)
        s = s[m.end() :]
        if not relation.endswith(","):
            s = s.removeprefix(",")
    if not s:
        return
    return tuple(guards), s


def clauses(raw):
    s = surface(raw)
    try:
        cuts = split_outer(s, CONNECT)
    except ValueError:
        return
    if len(cuts) > 5:
        return
    parts = []
    start = 0
    for m in cuts:
        stem = s[start : m.end()]
        end = next(e for e in END if stem.endswith(e))
        parts.append(stem[: -len(end)] + END[end])
        start = m.end() + int(s[m.end() :].startswith(","))
    parts.append(s[start:])
    first = prefix(parts[0])
    if not first:
        return
    guards, parts[0] = first
    # A topic introduced before the local condition owns the predicate,
    # not the actor explicitly named inside that condition.
    role = ROLE.match(parts[0])
    if not guards and role and role[0][-1] in "은는":
        inner = prefix(parts[0][role.end() :])
        if inner and inner[0]:
            guards, body = inner
            parts[0] = role[0] + body
    predicates = []
    for part in parts:
        # Propagating a prefix to a new explicit actor is ambiguous.
        if guards and predicates and ROLE.match(part):
            return
        p = resolve(part, predicates[-1] if predicates else None)
        if not p:
            return
        predicates.append(p)
    return guards, tuple(predicates)
