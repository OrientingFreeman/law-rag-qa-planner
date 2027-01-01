"""381. Connect observed roles to events. Do not invent missing participants."""

from dataclasses import dataclass
import re
from .dep384_morph import dependencies, BOUNDARY
from .syntax322_korean import ACTOR
from .match366_frame import surface

PERSON = re.compile(
    rf"^(?:{ACTOR}|경찰관|배심원|사법경찰관리|당사자|신청인|항소인|재판부|법원사무관|참여인|감정인|법정대리인|[甲乙丙丁])$"
)
TIME = re.compile(
    r"^(?:[가-힣]{1,12}(?:기간|기일|시점|이후|이전|당시|직후|전후|경과|시마다)|[0-9]+(?:일|월|년|시간|분))$"
)
LINKS = {
    "subject",
    "topic",
    "object",
    "recipient",
    "time",
    "start",
    "end",
    "source",
    "setting",
    "means",
}


@dataclass(frozen=True)
class Event:
    predicate: int
    start: int
    end: int
    kind: str
    arguments: tuple


def events(raw):
    arcs = dependencies(raw)
    groups = {}
    for i, arc in enumerate(arcs):
        role = arc.relation
        name = arc.stem
        if role == "time" or TIME.fullmatch(name):
            role = "time"
        elif role in ("subject", "topic") and PERSON.fullmatch(name):
            role = "actor"
        elif role not in LINKS:
            continue
        if arc.head >= 0:
            groups.setdefault(arc.head, []).append((role, name, i))
    start = 0
    out = []
    for i, arc in enumerate(arcs):
        if arc.relation not in BOUNDARY:
            continue
        out.append(Event(i, start, arc.end, arc.relation, tuple(groups.get(i, ()))))
        start = arc.end
    return arcs, tuple(out)


def ordered(raw):
    """Canonicalize a complete, flat argument list, never relative modifiers.

    The fallback is a lossless surface key. In particular, a bare noun or
    adverb cannot disappear when a recognized actor happens to be nearby.
    """
    text = surface(raw)
    if not text:
        return
    # Give a fragment an artificial final node solely to read case arcs.
    arcs, es = events(raw + " 한다")
    if len(es) != 1 or len(arcs) < 3:
        return
    roles = {}
    for arc in arcs[:-1]:
        if arc.head != es[0].predicate or not arc.stem:
            return
        role = arc.relation
        if role in ("subject", "topic"):
            if not PERSON.fullmatch(arc.stem):
                return
            role = "actor"
        elif role == "object":
            if not re.fullmatch(r"[가-힣]{2,18}", arc.stem) or arc.stem.endswith(
                ("만", "도", "등", "것", "때")
            ):
                return
        elif role == "recipient":
            if arc.suffix != "에게" or not PERSON.fullmatch(arc.stem):
                return
        elif role == "time":
            if arc.suffix:
                return
        elif role != "means" or arc.stem != "직권으로":
            return
        if role in roles:
            return
        roles[role] = arc.stem
    if "actor" in roles and "object" in roles:
        return tuple(sorted(roles.items()))
