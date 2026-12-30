"""Explicit, subject-scoped procedural observations. No assumed consent or case result."""

from collections import defaultdict
from dataclasses import dataclass, asdict
from datetime import datetime
import re
from .exam_clock import PERSON
from .exam_claims import ROLES
from .exam_fact_bindings import SENTENCE, extract
from .exam_modality import standard
from .exam_live import digest

WHEN = re.compile(r"(?:(\d{4})년(\d{1,2})월(\d{1,2})일(\d{1,2})시(?:(\d{1,2})분)?에?)?")
ROLE = re.compile(rf"({ROLES})(이다|이되었다|가되었다|으로변경되었다|로변경되었다)")
PHASE = re.compile(r"(수사|공판|항소심|상고심|재심)단계(?:에서|에)")
SUBJECT = re.compile(rf"({PERSON})[은는이가]")
THING = r"(?:[A-Z가-힣0-9]{0,8}(?:자료|문서|조서|증거물|진술서|녹음파일|통화녹음|감정서|기록|증거))"
EVIDENCE = re.compile(rf"({THING})[을를](작성|생성|수집|확보|압수|제출|송부)(?:하였다|했다)")
CONSENT = re.compile(
    rf"({THING})(?:에대한증거동의를|에대하여증거로함에|에대하여)(동의|동의하지않|철회|취소|승낙|동의를철회)(?:하였다|했다|았다)"
)
BLOCK = re.compile(r"주장|했다면|가정|여부|이라고|다툼|불분명|[“”‘’]|추정|듯하다|경우|라면")


@dataclass(frozen=True)
class Event:
    subject: str
    key: str
    action: str
    phase: str
    when: str
    ref: str
    sequence: int


class History:
    def __init__(self, passage):
        self.events = defaultdict(list)
        self.uncertain = set()
        self.passages = {}
        self.facts = extract(passage)
        for i, part in enumerate(SENTENCE.split(passage.strip())):
            raw = part.strip()
            s = standard(raw)
            if not s:
                continue
            if BLOCK.search(s):
                self.uncertain.update(re.findall(PERSON, s))
                continue
            subject = SUBJECT.match(s)
            if not subject:
                continue
            who = subject[1]
            s = s[subject.end() :]
            m = WHEN.match(s)
            try:
                when = datetime(*(int(p or 0) for p in m.groups())).isoformat() if m[1] else ""
            except ValueError:
                self.uncertain.add(who)
                continue
            s = s[m.end() :]
            phase = ""
            if p := PHASE.match(s):
                phase = p[1]
                s = s[p.end() :]
            if r := ROLE.fullmatch(s):
                key = "role"
                action = r[1]
            elif r := EVIDENCE.fullmatch(s) or CONSENT.fullmatch(s):
                key = ("object:" if r.re is EVIDENCE else "consent:") + r[1]
                action = r[2]
            else:
                if re.search(rf"{ROLES}|동의|철회|승낙|취소|제출|수집|압수", s):
                    self.uncertain.add(who)
                continue
            ref = digest(raw)
            self.passages[ref] = raw
            self.events[who, key].append(Event(who, key, action, phase, when, ref, i))
        for rows in self.events.values():
            rows.sort(key=lambda e: (e.when, e.sequence))

    def view(self, who, key, at=None, phase=""):
        if who in self.uncertain:
            return ()
        rows = self.events.get((who, key), ())
        if len(rows) > 1 and (
            not all(e.when for e in rows) or len({e.when for e in rows}) != len(rows)
        ):
            return ()
        if at:
            bound = datetime.fromisoformat(at).isoformat()
            if any(not e.when for e in rows):
                return ()
            rows = [e for e in rows if e.when <= bound]
        if phase:
            rows = [e for e in rows if e.phase == phase]
        return tuple(rows)

    def bind(self, claim):
        m = re.fullmatch(rf"({PERSON})[은는이가]\s+현재\s+(.+)", claim.strip())
        if not m or re.search(PERSON + "|공동|종전|과거|대리|당시|다른|주장", m[2]):
            return
        rows = self.view(m[1], "role")
        if not rows:
            return
        actor = rows[-1].action
        if any(
            k[0] != m[1] and any(e.action == actor for e in events)
            for k, events in self.events.items()
        ):
            return
        particle = "은" if (ord(actor[-1]) - 0xAC00) % 28 else "는"
        return actor + particle + " " + m[2], [e.ref for e in rows]

    def trail(self):
        return dict(
            events=[asdict(e) for k in sorted(self.events) for e in self.events[k]],
            ambiguous=len(self.uncertain),
        )

    def fact(self, condition):
        if set(re.findall(PERSON, condition)) & self.uncertain:
            return None, []
        if m := re.fullmatch(rf"({PERSON})[이가은는]({THING})에대하여동의하였다", condition):
            rows = self.view(m[1], "consent:" + m[2])
            # Withdrawal says nothing by itself about the legal effect of past consent.
            if len(rows) != 1 or rows[0].action not in ("동의", "동의하지않"):
                return None, []
            return rows[0].action == "동의", [rows[0].ref]
        return self.facts.test(condition), self.facts.supports(condition)
