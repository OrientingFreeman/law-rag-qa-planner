"""457. Match a complete conditional result, retaining its modality and object."""

from dataclasses import dataclass
import re
from .guard456_frame import frame, conditions, JOINED, ALTERNATIVES
from .guard456_logic import UNSAFE
from .effect438_forms import formula
from .match366_frame import surface


@dataclass(frozen=True)
class Claim:
    action: str
    subject: str
    value: str
    query: str
    premises: tuple = ()


# Compare only explicit alternatives in the same family. A possibility,
# an actual effect and a duty are three different predicates.
FAMILIES = {
    "possible": (("될수있다", "될수도있다"), ("될수없다", "될수는없다")),
    "violation": (("위배된다", "위반된다"), ("위배되지않는다", "위반되지않는다")),
    "transfer": (("이심된다",), ("이심되지않는다",)),
    "repair": (("보정된다",), ("보정되지않는다",)),
    "challenge": (("다툴수있다",), ("다툴수없다", "다툴수는없다")),
    "decision_duty": (
        ("결정을내려야한다", "결정을하여야한다", "결정을해야한다"),
        ("결정을할필요가없다",),
    ),
    "recognition": (("인정된다",), ("인정되지않는다",)),
    "class": (("해당한다",), ("해당하지않는다",)),
    "permission": (("허용된다",), ("허용되지않는다",)),
}
ENDINGS = tuple(
    sorted(
        (
            (a, v, t)
            for a, pair in FAMILIES.items()
            for v, terms in zip(("yes", "no"), pair)
            for t in terms
        ),
        key=lambda t: -len(t[2]),
    )
)
SECOND = re.compile(
    "위하여는|여부|하므로|하고,|있고|없고|지만|아니라|거나|다음|및|그이후|만을|하여야|(?:할|될)수|기준으로|절차상하자와|불문하고|아닌|하지않|다만|이면서|제외|한하여"
)


def terminal(raw):
    f = frame(raw)
    if not f or UNSAFE.search(f.reconstructed) or "exception" in f.path:
        return
    if any(
        JOINED.search(p.clause.body) or ALTERNATIVES.search(p.clause.body)
        for p in f.parts
    ):
        return
    s = re.sub("지아니한다$", "지않는다", f.tail)
    for action, value, end in ENDINGS:
        if not s.endswith(end):
            continue
        subject = s[: -len(end)]
        if len(subject) < 2 or SECOND.search(subject):
            return
        return formula(
            "terminal", Claim(action, subject, value, f.reconstructed, conditions(f))
        )


def compare(x, y):
    if (x.subject, x.action) != (y.subject, y.action):
        return "different_effect", None
    if x.premises != y.premises:
        return "different_guard", None
    if x.value != y.value and any(g[0] != "ordinary" for g in x.premises):
        return "restriction", None
    return "terminal", x.value == y.value
