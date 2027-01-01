"""416. Keep every cue local. Missing roles are never copied from another clause."""

from dataclasses import dataclass
import re
from .syntax322_korean import ACTOR
from .clause420_split import GUARDS, outside, split

PERSON = (
    rf"(?:제[12]심법원|항소심|상고심|대법원|경찰관|항소인|상고인|{ACTOR})[甲乙丙丁]?"
)
ROLE = re.compile(
    rf"({PERSON})(에게|에의하여|으로부터|(?:과|와|및)(?=(?:검사|피고인|변호인)(?:모두|쌍방이))|쌍방이|모두|만|이|가|은|는)"
)
TIME = re.compile(
    "이전|이후|전까지|경과후|시점|그전의|기간내|당시|즉시|지체없이|한다음|은다음|한후|된후"
)
NEG = re.compile("아니하|아니한|아니한채|아니다|않|없|못하|미제출|부정|불인정")
LIMIT = re.compile(
    "다만|예외|에한하여|경우에만|때에만|에대해서만|만을|에한해|만이유|부분만|한정|불구하고"
)


@dataclass(frozen=True)
class Local:
    clause: object
    actors: tuple
    recipients: tuple
    negative: tuple
    timing: tuple
    limits: tuple


def local(c):
    s = outside(c.body + c.marker)
    actors = []
    recipients = []
    for m in ROLE.finditer(s):
        if m[2] == "에게":
            recipients.append(m[1])
        elif m[2] != "으로부터":
            actors.append(m[1])
    return Local(
        c,
        tuple(actors),
        tuple(recipients),
        tuple(NEG.findall(s)),
        tuple(TIME.findall(s)),
        tuple(LIMIT.findall(s)),
    )


def analyze(raw):
    return tuple(local(c) for c in split(raw))


def features(parts):
    flags = set()
    guards = [p for p in parts if p.clause.relation in GUARDS]
    if not guards:
        return ("no_outer_condition",)
    flags.add("outer_condition")
    if len(guards) > 1:
        flags.add("nested")
    if len({a for p in parts for a in p.actors}) > 1:
        flags.add("multiple_actors")
    if any(p.negative for p in parts[:-1]):
        flags.add("premise_negative")
    if parts[-1].negative:
        flags.add("result_negative")
    if any(p.limits for p in parts):
        flags.add("restricted")
    if any(p.timing for p in parts):
        flags.add("time")
    return tuple(sorted(flags))
