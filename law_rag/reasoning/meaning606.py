"""601–606. One condition/effect representation for questions and original reasons."""

from collections import defaultdict
from dataclasses import asdict, dataclass
from functools import lru_cache
import re

from .auto594 import canonical, propositions
from .auto600 import Reader as Prior
from .auto570 import digest
from .meaning_atom import terminal

ACTOR = re.compile(
    r"(사법경찰관|경찰관|항소법원|상고법원|법원|검사|피고인|피의자|변호인|피해자|증인|재판장|고소인|감정인)(?:은|는|이|가)"
)
TIME = re.compile(
    r"제\d+심|판결선고전|공소제기(?:전|후)|\d+(?:일|개월|시간|년)(?:이내|이상|이하|미만|전|후)?"
)
ARTICLE = re.compile(
    r"(?:형사소송법|형사소송규칙)?제\d+조(?:의\d+)?(?:제\d+항)?(?:제\d+호)?"
)
BOUNDARY = re.compile(
    r"(경우에만|때에만|경우에는|때에는|경우는|때는|경우에|때에|경우|때)(?!라도|도|까지|부터|의|만|마다|를|로|와|나|이면|인지|임|라)"
)
RISK = re.compile(
    r"다만|제외|특별한사정|예외|원칙적|불구하고|달리|아니면|한하여|에만|오직|반드시|하더라도|경우에도|때에도|거나|또는|아니라|없으나|다\.|[“”‘’]"
)
ENDING = re.compile(
    r"(한다|된다|있다|없다|아니다|않는다|이다)고(?:봄이옳다|보는것이타당하다|보아야할것이다|할것이다)$"
)


@dataclass(frozen=True)
class Scope:
    subject: tuple
    clock: tuple
    authority: tuple
    premise: str
    direction: str
    action: str
    modality: str


@dataclass(frozen=True)
class Statement:
    scope: Scope
    sign: bool
    guarded: bool


def wording(text):
    s = canonical(text)
    s = ENDING.sub(r"\1", s)
    s = re.sub(r"에대해(?=[가-힣])", "에대하여", s)
    s = re.sub(
        r"(신청|청구|제기|제출|변경|철회|진술|항고|상소|취소|포기|선임|송달|교부|압수|발부|수사|기각|허가)(?:을|를)할수",
        r"\1할수",
        s,
    )
    s = re.sub(
        r"(검사|법원|피고인|변호인|피의자|증인)의(신청|청구|동의|승낙|진술|자백|출석|상소|항고|제출)(?=[이가을를에])",
        r"\1\2",
        s,
    )
    return s


@lru_cache(maxsize=16384)
def parse(text):
    s = wording(text)
    a = terminal(s)
    stem = a.stem if a else s
    cuts = list(BOUNDARY.finditer(stem))
    premise, way, action = "", "bare", stem
    if len(cuts) == 1 and cuts[0].start() > 0:
        m = cuts[0]
        premise = stem[: m.start()]
        way = "only" if m[0].endswith("만") else "if"
        action = stem[m.end() :].lstrip(",")
    scope = Scope(
        tuple(ACTOR.findall(stem)),
        tuple(TIME.findall(stem)),
        tuple(ARTICLE.findall(stem)),
        premise,
        way,
        action,
        a.family if a else "literal",
    )
    return Statement(
        scope, a.positive if a else True, bool(RISK.search(s) or len(cuts) > 1)
    )


def compare(a, b):
    if a.scope != b.scope or a.guarded or b.guarded or not a.scope.action:
        return None
    if a.sign == b.sign:
        return True
    if a.scope.modality in {
        "permission",
        "duty",
        "admissible",
        "membership",
        "force",
        "recognition",
        "application",
    } and not re.search("아니|않|못|및|없이", a.scope.action):
        return False


class Reader(Prior):
    stage = 606

    def __init__(self, docs):
        super().__init__(docs)
        self.semantic = defaultdict(list)
        for rr in self.rules.values():
            for r in rr:
                for t in propositions(r.text):
                    self.semantic[parse(t).scope].append(r)

    def relation(self, text, rule):
        vote = super().relation(text, rule)
        if vote is not None:
            return vote
        votes = {compare(parse(text), parse(t)) for t in propositions(rule.text)} - {
            None
        }
        return votes.pop() if len(votes) == 1 else None

    def candidates(self, q, hits):
        seen = set()
        found = False
        for r in super().candidates(q, hits):
            if r not in seen:
                yield r
                seen.add(r)
                found |= self.relation(q.text, r) is not None
        if found:
            for r in self.semantic.get(parse(q.text).scope, ()):
                if r not in seen and self.active(r, q.day):
                    seen.add(r)
                    yield r

    def decide(self, q):
        check, log = super().decide(q)
        a = parse(q.text)
        log["frame"] = digest(asdict(a))
        for proof in check["proofs"]:
            proof["frame"] = log["frame"]
        return check, log

    def verify(self, q, proof):
        super().verify(q, proof)
        if proof.get("frame") != digest(asdict(parse(q.text))):
            raise ValueError("detached statement")
