"""417. Match a complete ordered hypothesis, not just a shared consequent."""

from dataclasses import dataclass
import re
from .match366_frame import surface
from .dep384_logic import Formula, literal
from .role414_voice import modal
from .clause420_scope import analyze
from .clause420_split import GUARDS

UNSAFE = re.compile(
    r"다만|예외|준용|전항|전조|다음각|제\d+조|오직|항상|무조건|원칙적|다음날부터|이사건|[甲乙丙丁A-Z“”‘’「」『』()\[\].?!;]|위와같|그러한|각호|제외|불구하고"
)
ENDING = re.compile(r"(?P<stem>할수있|할수없|하여야하|허용되|인정되)(?:으며|고),?")
FORMS = {
    "경우,": "경우에는",
    "경우": "경우에는",
    "경우에": "경우에는",
    "경우는": "경우에는",
}


@dataclass(frozen=True)
class Conditional:
    guards: tuple
    predicate: tuple
    sign: bool
    invertible: bool


def outcome(guards, s):
    # Voice changes apply only to an explicitly delimited final predicate.
    a = modal(s)
    if a and not a.guard:
        return Conditional(
            guards,
            ("act", a.actor, a.recipient, a.obj, a.action, a.family),
            a.sign,
            True,
        )
    x = literal(s)
    if (
        x
        and not x.guards
        and not re.search(
            "경우|한때|더라도|한하여|그러나|하므로|있으며|하여야하고|으로서만", x.body
        )
    ):
        return Conditional(
            guards,
            ("surface", x.body, x.family),
            x.sign,
            x.invertible
            and not re.search(
                "하고|다고|않고|거나|아니|부족|때문|없어|한후|따라|와|및", x.body
            ),
        )


def read(raw):
    s = surface(raw)
    if not s or UNSAFE.search(s) or len(s) > 550:
        return
    parts = analyze(s)
    prefix = []
    for p in parts:
        c = p.clause
        if c.relation not in GUARDS:
            break
        marker = c.marker.rstrip(",")
        # A concessive or necessary condition is never promoted to a
        # sufficient one. Only particles of the same case marker vary.
        if (
            len(c.body) < 3
            or len(prefix) >= 4
            or re.search("또는|거나|경우|한하여|하였으나|하면서|(?:아니)?하고$", c.body)
        ):
            return
        prefix.append((c.body, c.relation, FORMS.get(marker, marker)))
    if not prefix or len(parts) <= len(prefix):
        return
    tail = s[parts[len(prefix)].clause.start :]
    if len(prefix) != len(parts) - 1 and any(
        p.clause.relation != "and" for p in parts[len(prefix) : -1]
    ):
        return
    pieces = []
    cursor = 0
    for m in ENDING.finditer(tail):
        stem = m["stem"]
        if stem.endswith("하"):
            stem = stem[:-1] + "한"
        elif stem.endswith("되"):
            stem = stem[:-1] + "된"
        pieces.append(tail[cursor : m.start()] + stem + "다")
        cursor = m.end()
    pieces.append(tail[cursor:])
    leaves = tuple(outcome(tuple(prefix), p) for p in pieces)
    if len(leaves) > 4 or not all(leaves):
        return
    if len(leaves) > 1:
        if any(x.predicate[0] != "act" for x in leaves) or len(
            {x.predicate for x in leaves}
        ) != len(leaves):
            return
    return Formula("and", leaves, "conditional")


def compare(a, b):
    if a.guards != b.guards:
        return "guard" if a.predicate == b.predicate else "unrelated", None
    if a.predicate != b.predicate:
        return "effect", None
    if a.sign != b.sign and (
        not a.invertible or not b.invertible or any(g[1] != "if" for g in a.guards)
    ):
        return "restricted", None
    return "bound", a.sign == b.sign
