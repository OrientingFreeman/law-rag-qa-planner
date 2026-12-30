"""One proposition's factual environment. Its conclusion is never a premise."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
import re
from .exam_clock import PERSON
from .exam_claims import ROLES
from .exam_live import digest
from .exam_modality import standard
from .exam_readings import OBJECT, TRANSITIVE
from .inference_language import literal

SUB = rf"(?:{PERSON}|{ROLES}|그사람)"
EVENT = re.compile(
    rf"({SUB})[이가은는](?:(\d{{4}})년(\d{{1,2}})월(\d{{1,2}})일에?)?(?:(수사|공판|항소심|상고심)단계에서)?(?:({SUB})에게)?({OBJECT}|그서류|그기록)[을를]({TRANSITIVE})(하였다|했다|하지않았다)"
)
IDENTITY = re.compile(rf"({PERSON})[은는이가]({ROLES})이다")


@dataclass(frozen=True)
class Observation:
    actor: str
    recipient: str
    item: str
    action: str
    positive: bool
    day: str
    phase: str
    offset: tuple
    binding: str


class Facts:
    def __init__(self, context):
        self.hash = digest(context)
        self.observations = []
        self.facts = defaultdict(list)
        self.ambiguous = False
        self.roles = {}
        if not context.strip():
            return
        people = set()
        previous = None
        for match in re.finditer(r"[^.。]+", context):
            s = standard(match[0])
            if not s:
                continue
            binding = digest([self.hash, match.span(), match[0]])
            if m := IDENTITY.fullmatch(s):
                if m[1] in self.roles or m[2] in self.roles.values():
                    self.ambiguous = True
                self.roles[m[1]] = m[2]
                people.add(m[1])
                continue
            if m := EVENT.fullmatch(s):
                actor, y, month, day, phase, to, item, act, end = m.groups()
                if actor == "그사람":
                    if len(people) != 1:
                        self.ambiguous = True
                        continue
                    actor = next(iter(people))
                if to == "그사람":
                    self.ambiguous = True
                    continue
                people.add(actor)
                if to:
                    people.add(to)
                if item.startswith("그"):
                    if item[1:] != previous:
                        self.ambiguous = True
                        continue
                    item = previous
                previous = item
                try:
                    stamp = date(int(y), int(month), int(day)).isoformat() if y else ""
                except ValueError:
                    self.ambiguous = True
                    continue
                self.observations.append(
                    Observation(
                        actor,
                        to or "",
                        item,
                        act,
                        end != "하지않았다",
                        stamp,
                        phase or "",
                        match.span(),
                        binding,
                    )
                )
                continue
            atom = literal(s)
            if atom and atom.kind == "exists":
                self.facts[atom].append(binding)
            else:
                self.ambiguous = True
        for e in self.observations:
            # Never erase temporal, procedural or recipient qualifiers when binding.
            who = self.roles.get(e.actor, e.actor)
            if e.day or e.recipient or e.phase or not re.fullmatch(ROLES, who):
                continue
            if who in self.roles.values() and who in people:
                self.ambiguous = True
                continue
            value = literal(
                who + "가" + e.item + "을" + e.action + ("하였다" if e.positive else "하지않았다")
            )
            if value and value.kind in ("past", "not_past"):
                self.facts[value].append(e.binding)
        if self.ambiguous:
            self.facts.clear()

    def resolve(self, query):
        """Replace one uniquely identified grammatical subject, preserving the rest."""
        if self.ambiguous:
            return
        m = re.fullmatch(rf"({PERSON})[이가은는]\s+(.+)", query)
        if not m:
            return query
        if m[1] not in self.roles or re.search(PERSON, m[2]):
            return
        role = self.roles[m[1]]
        return role + ("은" if (ord(role[-1]) - 44032) % 28 else "는") + " " + m[2]
