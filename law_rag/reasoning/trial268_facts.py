"""264. Bind observations to original spans. A claim's effect never supplies its facts."""

from dataclasses import asdict, dataclass
import re
from .exam_case_transfer import allegations, observations
from .exam_clock import PERSON
from .exam_live import digest
from .inference_facts import Facts
from .logic_tree import clean, split_outer

END = re.compile(r"(?<=다)[.。]")
ROLE = r"피고인|피의자|검사|변호인|피해자|증인|사법경찰관|재판장|법원"
NAME = re.compile(rf"({PERSON})[은는이가]({ROLE})이다")
INTRO = re.compile(rf"({ROLE})({PERSON})(?=[은는이가의에])")
ACTION = re.compile(
    "체포|기소|구속|압수|수색|녹음|진술|신청|선정|철회|동의|거부|송달|자백|제출|착수|심리"
)
OBJECT = re.compile("전자문서|녹음파일|의견서|영장|변호인|증거물|기록")
STAGE = re.compile("수사단계|공판단계|제1심|항소심|상고심|재심")
PRONOUN = re.compile(r"그사람|그피고인|그피의자")


@dataclass(frozen=True)
class Observed:
    origin: str
    start: int
    end: int
    fingerprint: str
    value: str
    actors: tuple
    recipients: tuple
    events: tuple
    items: tuple
    phases: tuple
    dates: tuple
    negative: bool

    def bind(self):
        return digest(asdict(self))


def chunks(text):
    start = 0
    for m in split_outer(text, END):
        yield start, m.start()
        start = m.end()
    if text[start:].strip():
        yield start, len(text)


def observe(text, origin):
    rows = []
    for a, b in chunks(text):
        raw = text[a:b]
        s = clean(raw)
        if not s:
            raise ValueError("empty statement")
        detail = observations(s)
        rows.append(
            Observed(
                origin,
                a,
                b,
                digest(raw),
                s,
                tuple(re.findall(rf"({PERSON}|{ROLE})[이가은는]", s)),
                tuple(re.findall(rf"({PERSON}|{ROLE})(?:에게|로부터|으로부터)", s)),
                tuple(ACTION.findall(s)),
                tuple(OBJECT.findall(s)),
                tuple(STAGE.findall(s)),
                tuple(detail["dates"]),
                bool(re.search("없|않|아니|못하|거부", s)),
            )
        )
    return rows


class Scene:
    def __init__(self, text, context=""):
        self.query = digest([text, context])
        rows = observe(text, "claim")
        if not rows:
            raise ValueError("missing conclusion")
        self.effect = rows[-1]
        self.facts = observe(context, "context") + rows[:-1]
        self.comparison = allegations(text)
        self.roles = {}
        self.ambiguous = False
        self.events = Facts(context).observations
        for row in self.facts:
            for m in (NAME.fullmatch(row.value), INTRO.match(row.value)):
                if not m:
                    continue
                who, role = m.groups() if m.re is NAME else m.groups()[::-1]
                if (
                    self.roles.setdefault(who, role) != role
                    or list(self.roles.values()).count(role) > 1
                ):
                    self.ambiguous = True

    def resolved(self):
        # A restricted projection for complete matching, never for quoted case narratives.
        if self.ambiguous or self.comparison:
            return
        values = []
        known = set()
        for row in self.facts:
            s = row.value
            m = NAME.fullmatch(s)
            if m:
                known.add(m[1])
                continue
            if m := INTRO.match(s):
                known.add(m[2])
                s = m[1] + s[m.end() :]
            names = set(re.findall(PERSON, s))
            if not names <= known:
                return
            if PRONOUN.search(s):
                if len(known) != 1:
                    return
                role = self.roles[next(iter(known))]
                if any(p not in ("그사람", "그" + role) for p in PRONOUN.findall(s)):
                    return
                s = PRONOUN.sub(role, s)
            for name in names:
                s = s.replace(name, self.roles[name])
            values.append(s)
        return tuple(values)

    def audit(self):
        return dict(
            query=self.query,
            facts=[r.bind() for r in self.facts],
            events=digest([asdict(e) for e in self.events]),
            conclusion=self.effect.bind(),
            roles=digest(self.roles),
            ambiguous=self.ambiguous,
            changed=self.comparison["changed"] if self.comparison else [],
        )
