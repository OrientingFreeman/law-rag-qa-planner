"""Typed clauses. Keep the entire governed expression and the direction of a condition."""

from dataclasses import dataclass
import re
from .exam_modality import standard
from .exam_claims import ROLES
from .exam_readings import OBJECT, TRANSITIVE
from .joint_meaning import normalize


@dataclass(frozen=True, order=True)
class Literal:
    core: str
    kind: str
    positive: bool = True

    def opposite(self):
        return Literal(self.core, self.kind, not self.positive)

    def compare(self, other):
        if self == other:
            return True
        if self == other.opposite():
            return False


KINDS = {
    "의무": ("duty", True),
    "의무없음": ("duty", False),
    "허용": ("permission", True),
    "금지": ("permission", False),
    "유효": ("effect", True),
    "무효력": ("effect", False),
    "past": ("past", True),
    "not_past": ("past", False),
    "now": ("now", True),
    "not_now": ("now", False),
}
PASSIVE = re.compile(
    rf"({OBJECT})[이가은는]({ROLES})에의하여({TRANSITIVE})(될수없다|될수있다|되어야한다|될필요가없다)"
)
VOICE = {"될수없다": "금지", "될수있다": "허용", "되어야한다": "의무", "될필요가없다": "의무없음"}
ALTERNATIVES = (
    ("할의무가없는것은아니다", "해야한다"),
    ("할수없는것은아니다", "할수있다"),
    ("할필요가있는것은아니다", "할의무가없다"),
    ("하는것은허용되지않는다", "할수없다"),
    ("하는것이가능하다", "할수있다"),
    ("하는것이불가능하다", "할수없다"),
    ("할것을요한다", "해야한다"),
)
# The limit/exception parser must consume these, never leave them as an unqualified fact.
OPAQUE = re.compile(
    r'다만|그러나|제외|경우에는|때에는|경우에만|때에만|없는한|에한하여|에한해|아니면|때문에|그러하지|주장|전항|각호|다음과같|준용|다음각|거나|여부|또는|라면|[.?!“”‘’"<>;]'
)


def literal(text):
    s = standard(text)
    if not s or OPAQUE.search(s) or not s.endswith("다"):
        return
    if re.search(
        "할수있고|할수없고|해야하고|할수있지만|할수없지만|해야하지만|없으나|있으나|있으며|없으며|한다면|하더라도|거든|어야만|하지않는한|하지아니하는한|에만|때만|전제하에",
        s,
    ):
        return
    if m := PASSIVE.fullmatch(s):
        return Literal("|".join((m[2], m[1], m[3])), *KINDS[VOICE[m[4]]])
    for a, b in ALTERNATIVES:
        if s.endswith(a):
            base = s[: -len(a)]
            if base.endswith(("아니", "않", "못", "하지")):
                return
            s = base + b
            break
    meaning = normalize(s)
    if meaning and meaning.mode in KINDS:
        return Literal(meaning.core, *KINDS[meaning.mode])
    if m := re.fullmatch(r"(.{2,}(?:이|가|은|는))(있|없)다", s):
        return Literal(m[1], "exists", m[2] == "있")
    if m := re.fullmatch(r"(.{2,}에)(해당한다|해당하지않는다)", s):
        return Literal(m[1], "membership", m[2] == "해당한다")
    if meaning and meaning.form == "literal":
        return Literal(meaning.core, "verbatim")


def prerequisite(s):
    """Return only affirmatively stated conditions with a known finite form."""
    if m := re.fullmatch(r"(.{2,}[이가은는])(있|없)는", s):
        return literal(m[1] + m[2] + "다")
    if m := re.fullmatch(r"(.+)(하였|했|되었|됐|하|되|하지않았|되지않았)(?:을|는)", s):
        return literal(m[1] + {"하": "한다", "되": "된다"}.get(m[2], m[2] + "다"))
    if m := re.fullmatch(r"(.{2,})(한|된)", s):
        return literal(m[1] + ("하였다" if m[2] == "한" else "되었다"))
    if m := re.fullmatch(r"(.{2,})(할수있|할수없)는", s):
        return literal(m[1] + m[2] + "다")
