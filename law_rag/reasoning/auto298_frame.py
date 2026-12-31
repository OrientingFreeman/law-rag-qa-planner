"""294. Typed terminal effects and the complete scope of the governed action."""

from dataclasses import dataclass
import re
from .auto298_text import normalize, WHEN, DEPENDENT, APPLICATION
from .exam_claims import ROLES
from .exam_doctrine import DANGER

# Each pair is a single predicate and its negation. No general negation stripping.
PAIRS = {
    "permission": ("할수있다", "할수없다"),
    "possible": ("될수있다", "될수없다"),
    "duty": ("해야한다", "할의무가없다"),
    "required": ("되어야한다", "될필요가없다"),
    "necessary": ("할필요가있다", "할필요가없다"),
    "permitted": ("허용된다", "허용되지않는다"),
    "admitted": ("인정된다", "인정되지않는다"),
    "within": ("해당한다", "해당하지않는다"),
    "violation": ("위반된다", "위반되지않는다"),
    "contrary": ("반한다", "반하지않는다"),
    "lawful": ("적법하다", "위법하다"),
    "established": ("성립한다", "성립하지않는다"),
    "effective": ("효력이있다", "효력이없다"),
    "evidence": ("증거능력이있다", "증거능력이없다"),
    "can_view": ("볼수있다", "볼수없다"),
    "include": ("포함된다", "포함되지않는다"),
    "valid": ("유효하다", "무효이다"),
    "applies": ("적용된다", "적용되지않는다"),
    "reason": ("이유가있다", "이유가없다"),
    "required_form": ("필요하다", "필요하지않다"),
}
ENDS = sorted(
    ((end, name, i == 0) for name, pair in PAIRS.items() for i, end in enumerate(pair)),
    key=lambda p: -len(p[0]),
)
ROLE = re.compile(rf"({ROLES}|항소법원|상고법원)(?:이|가|은|는)")
LIMIT = re.compile(
    "원칙적으로|특별한사정|다만|예외|불구하고|제외|한하여|한해|없는한|반드시|경우에만|때에만|오로지|아니면|한정|특단의사정|원칙상"
)
CONDITION = re.compile(
    r"경우(?:에는|에도|에만|에|라면|라하더라도)?|때에는|때에만|(?<![0-9])이상|(?:하|이|없|있|한)다면|더라도|없는한|한하여|한때|하였으면|인때"
)
UNSAFE = re.compile(
    r"\?|[;!]|[.](?!\d)|아니할수|않을수|할수없지|여부를|주장한다|라고한다|[甲乙丙丁]|위판결|이와같은|위규정|위와같은|같은법|전항|위조항|앞서본|구형사소송법|제\d+조의규정이개정"
)
ALIAS = (
    ("할의무가있다", "해야한다"),
    ("허용되지아니한다", "허용되지않는다"),
    ("될수는없다", "될수없다"),
    ("할수는있다", "할수있다"),
    ("볼수는없다", "볼수없다"),
)


@dataclass(frozen=True)
class Frame:
    stem: str
    effect: str
    sign: bool
    roles: tuple
    conditions: tuple
    limits: tuple

    @property
    def key(self):
        return (self.stem, self.effect, self.roles, self.conditions, self.limits)

    def sentence(self, reverse=False):
        return self.stem + PAIRS[self.effect][int(self.sign == reverse)]


def parse(text):
    s = normalize(text)
    if (
        len(s) > 520
        or DEPENDENT.search(s)
        or APPLICATION.search(s)
        or DANGER.search(s)
        or UNSAFE.search(s)
    ):
        return
    for a, b in ALIAS:
        if s.endswith(a):
            s = s[: -len(a)] + b
            break
    for ending, kind, sign in ENDS:
        if s.endswith(ending):
            stem = s[: -len(ending)]
            if len(stem) < 12 or stem.endswith(
                ("아니", "않지", "못", "아니지", "아니라고", "아니라고는")
            ):
                return
            # Preserve even unrecognized modifiers in the key.
            guards = tuple((m.start(), m.end(), m[0]) for m in CONDITION.finditer(stem))
            limits = tuple((m.start(), m.end(), m[0]) for m in LIMIT.finditer(stem))
            return Frame(stem, kind, sign, tuple(ROLE.findall(stem)), guards, limits)
