"""362. Preserve the complete actor, event, guard and signed legal consequence."""

from dataclasses import asdict, dataclass
import re
from .exam_live import digest
from .syntax322_korean import compact, MENTION

# Use a separate effect family for each modality. Permission is not obligation.
ENDINGS = (
    ("permission", "할수있다", "할수없다"),
    ("duty", "하여야한다", "할필요가없다"),
    ("membership", "에해당한다", "에해당하지않는다"),
    ("effect", "효력이있다", "효력이없다"),
    ("reach", "미친다", "미치지않는다"),
)


@dataclass(frozen=True)
class Effect:
    actor: tuple
    condition: str
    action: str
    family: str
    value: str

    def identity(self):
        return self.actor, self.condition, self.action, self.family


@dataclass(frozen=True)
class Frame:
    kind: str
    scope: str
    effects: tuple

    @property
    def stamp(self):
        return digest(asdict(self))

    @property
    def identity(self):
        return self.kind, self.scope, tuple(e.identity() for e in self.effects)


def surface(raw):
    return compact(raw).replace("ㆍ", "·").replace("․", "·")


def single(s):
    """Allow a signed comparison only for one complete, non-relative assertion."""
    if len(s) < 13 or re.search(
        r"[\[\].?!;①-⑳「」“”‘’]|또는|거나|다만|예외|및|만약|제외|준용|전항|각호|경우에만|"
        r"만이|가장|한하여|이상|그러나|라면|하더라도|이경우|제\d+조|당해|이사건|원심|라고|다고|하여야하고|있으며|없으며",
        s,
    ):
        return
    matches = [
        (family, sign, end)
        for family, yes, no in ENDINGS
        for sign, end in (("yes", yes), ("no", no))
        if s.endswith(end)
    ]
    if len(matches) != 1:
        return
    family, value, ending = matches[0]
    body = s[: -len(ending)]
    if re.search(
        r"없|아니|않|못|금지|불허|부정|,|그리고|이거나|하고$|이며|하고도", body
    ):
        return
    parts = re.split(r"((?:경우에는|때에는))", body)
    if len(parts) not in (1, 3):
        return
    condition = "".join(parts[:-1])
    action = parts[-1]
    if not action or len(action) < 3:
        return
    actors = tuple(m.groups() for m in MENTION.finditer(body))
    return Frame("single", "", (Effect(actors, condition, action, family, value),))


def compare(claim, source):
    if (
        not claim
        or not source
        or not claim.effects
        or claim.identity != source.identity
    ):
        return
    values = []
    for a, b in zip(claim.effects, source.effects, strict=True):
        domain = {"first", "last"} if a.family == "origin" else {"yes", "no"}
        if a.value not in domain or b.value not in domain:
            return
        values.append(a.value == b.value)
    return tuple(values)
