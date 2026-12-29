"""Scope-preserving diagnostics. Inferred subjects are hints, never proof text."""

import re
from dataclasses import dataclass
from .exam_auto import normal
from .exam_requirement_alignment import fields
from .exam_live import digest

ROLES = r"사법경찰관(?:리)?|수사기관|피고인|피의자|증인|변호인|검사|재판장|법원|판사|고소인|고발인|피해자"
ACTORS = re.compile(rf"({ROLES})(?:은|는|이|가)(?=\s|$)")
LIMITS = re.compile(r"경우에만|한하여|때에만|한해서|인경우에는|인때에는|라면|경우에는|때에는")
ORDER = re.compile(r"이전|이후|직후|에앞서|하기전에|한후|다음날|즉시|지체없이")
BOUND = re.compile(r"언제나|항상|예외없이|어떠한경우에도|반드시|일부|전부|원칙적으로|오직|한하여")
MEASURE = re.compile(r"\d+(?:시간|일|주일|개월|년|명|회|원)(?:이내|이상|이하|미만|초과)?")


@dataclass(frozen=True)
class Frame:
    actors: tuple
    inferred: str
    conditions: tuple
    procedure: tuple
    timing: tuple
    limits: tuple
    numbers: tuple
    polarity: tuple
    exception: bool
    components: tuple

    def trace(self):
        # Never persist original or reconstructed claim text in an audit.
        return dict(
            actors=self.actors,
            inferred=self.inferred,
            conditions=self.conditions,
            procedure=self.procedure,
            timing=self.timing,
            limits=self.limits,
            numbers=self.numbers,
            negations=len(self.polarity),
            exception=self.exception,
            components=[digest(x) for x in self.components],
        )


def components(text):
    # Only a complete conjunction with separate subjects licenses decomposition.
    parts = re.split(r"(?<=다)[.]\s*(?:그리고|또한)\s+", text.strip())
    if not 2 <= len(parts) <= 4 or not all(
        ACTORS.match(x) and x.rstrip(".").endswith("다") for x in parts
    ):
        return (text,)
    if re.search(r"다만|그러나|그 경우|그 때|이 경우|전항|예외|아니면|또는|제외|불구하고", text):
        return (text,)
    return tuple(parts)


def frame(stem, text):
    s = normal(text)
    actors = tuple(dict.fromkeys(ACTORS.findall(text)))
    shared = set(ACTORS.findall(stem.partition("?")[0]))
    inferred = (
        next(iter(shared)) if len(shared) == 1 and not actors and not re.search(ROLES, text) else ""
    )
    return Frame(
        actors,
        inferred,
        tuple(LIMITS.findall(s)),
        tuple(fields(text)["procedure"]),
        tuple(ORDER.findall(s)),
        tuple(BOUND.findall(s)),
        tuple(MEASURE.findall(s)),
        tuple(re.findall(r"아니|않|없|못하|금지|불허", s)),
        bool(re.search("다만|예외|불구하고|제외|한한다", s)),
        components(text),
    )
