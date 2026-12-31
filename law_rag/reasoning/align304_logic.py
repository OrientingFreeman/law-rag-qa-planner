"""302. A signed proposition retains the entire stem even where parsing is partial."""

from dataclasses import dataclass, asdict
import re
from .auto298_frame import Frame, ROLE
from .auto298_scope import obligations
from .align304_forms import read
from .exam_live import digest

TIME = re.compile(
    r"(?:\d+(?:일|월|년|시간|개월)(?:이내|이후|전|후)?|공소제기(?:전|후)|선고(?:전|후)|확정(?:전|후)|즉시|지체없이)"
)
OBJECT = re.compile(r"([가-힣]{1,24})(?:을|를)(?=[가-힣])")
EXCEPT = re.compile("다만|예외|제외|없는한|아니면|불구하고|특별한사정")
# A deliberately narrow conjunctive fragment. Do not infer from arbitrary Korean connectives.
IF = re.compile(r"^([가-힣]{2,18}(?:및[가-힣]{2,18})*)[이가]모두있는경우에는(.+)$")


@dataclass(frozen=True)
class Proposition:
    frame: Frame
    actors: tuple
    objects: tuple
    action: str
    conditions: tuple
    exceptions: tuple
    time: tuple
    tail: tuple

    @property
    def key(self):
        return self.frame.key, self.tail

    def trace(self):
        return dict(
            actors=self.actors,
            objects=self.objects,
            action=digest(self.action),
            conditions=self.conditions,
            exceptions=self.exceptions,
            temporal=self.time,
            qualifications=[digest(s) for s in self.tail],
            effect=self.frame.effect,
            polarity=self.frame.sign,
            signature=digest(asdict(self)),
        )


def structure(frame, tail=()):
    s = frame.stem
    start = frame.conditions[-1][1] if frame.conditions else 0
    governed = s[start:]
    actors = tuple((m.start(), m[1]) for m in ROLE.finditer(s))
    governed = ROLE.sub("", governed, count=1) if ROLE.match(governed) else governed
    markers = list(OBJECT.finditer(governed))
    objects = tuple(m[1] for m in markers)
    action = governed[markers[-1].end() :] if markers else governed
    return Proposition(
        frame,
        actors,
        objects,
        action,
        tuple(t for t in obligations(frame) if t[0] == "antecedent"),
        tuple((m.start(), m[0]) for m in EXCEPT.finditer(s)),
        tuple(TIME.findall(s)),
        tuple(tail),
    )


def proposition(text, tail=()):
    if f := read(text):
        return structure(f, tail)


def compare(a, b):
    """Directional results are for review, never sufficient for a certificate."""
    if not a or not b:
        return "insufficient"
    x, y = a.frame, b.frame
    if a.key == b.key:
        return "equivalent" if x.sign == y.sign else "contradiction"
    if (x.effect, x.sign, x.roles) != (y.effect, y.sign, y.roles):
        return "insufficient"
    if x.stem == y.stem:
        return "conditional"
    left, right = IF.fullmatch(x.stem), IF.fullmatch(y.stem)
    if (
        left
        and right
        and left[2] == right[2]
        and not (x.limits or y.limits or a.tail or b.tail)
        and not re.search("또는|아니|제외|만|혹은|없는|따라", left[1] + right[1])
    ):
        l, r = set(left[1].split("및")), set(right[1].split("및"))
        if l < r:
            return "forward"
        if l > r:
            return "reverse"
    if (
        a.action
        and a.action == b.action
        and a.objects == b.objects
        and (x.conditions != y.conditions or x.limits != y.limits or a.time != b.time)
    ):
        return "conditional"
    return "insufficient"
