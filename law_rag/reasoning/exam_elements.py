"""Extract auditable slots without promoting a missing argument to a positive fact."""

from dataclasses import dataclass, asdict
import re
from .exam_claims import ROLES, ORDER, MEASURE
from .exam_live import digest
from .exam_modality import predicate, standard, LIMIT
from .exam_requirement_alignment import PROCEDURE

ACTOR = re.compile(rf"({ROLES})(?=은|는|이|가)")
TARGET = re.compile(
    rf"({ROLES}|[가-힣]{{2,14}}(?:영장|신청|청구|결정|서류|조서|증거|재판|공소|자료)|증거|공소|서류|자료|판결)(?=에게|에대하|을|를)"
)
ACTION = re.compile(
    r"열람|등사|압수|송달|교부|체포|취소|변경|결정|선임|선정|제출|고지|허가|기각|인용|제기|통지|신청|발부|심문|신문|심판|조사|청구"
)
GUARD = re.compile(r"경우에만|때에만|경우에는|때에는|경우에도|때에도|한하여|없는한|아니면")
NEG = re.compile(r"아니|않|없|제외|못하")
EXCEPT = re.compile(r"다만|그렇지만|그러나|[.]단(?=[가-힣])|불구하고|제외|특별한사정")
CITATION = re.compile(r"제\d+조(?:의\d+)?(?:제\d+항)?(?:제\d+호)?")


@dataclass(frozen=True)
class Elements:
    actors: tuple
    objects: tuple
    actions: tuple
    positive: tuple
    negative: tuple
    exceptions: tuple
    timing: tuple
    procedure: tuple
    quantities: tuple
    restrictions: tuple
    references: tuple
    mode: str
    operative: str

    def differences(self, claim):
        result = {}
        for key, actual in asdict(self).items():
            wanted = getattr(claim, key)
            if actual or wanted:
                result[key] = (
                    "same"
                    if actual == wanted
                    else "missing" if not wanted else "added" if not actual else "changed"
                )
        return result

    def fingerprint(self):
        return digest(asdict(self))


def elements(text):
    # Keep the original word boundaries for grammatical objects. Never use isolated
    # matches as proof. A slot can describe more than one mentioned participant.
    p = predicate(text)
    s = standard(text)
    positive = []
    negative = []
    start = 0
    for m in GUARD.finditer(s):
        chunk = s[start : m.end()]
        (negative if NEG.search(chunk) else positive).append(digest(chunk))
        start = m.end()
    limits = list(EXCEPT.finditer(s))
    return Elements(
        tuple(ACTOR.findall(s)),
        tuple(TARGET.findall(text)),
        tuple(ACTION.findall(s)),
        tuple(positive),
        tuple(negative),
        tuple(digest(s[m.start() :]) for m in limits),
        tuple(ORDER.findall(s)),
        tuple(PROCEDURE.findall(s)),
        tuple(MEASURE.findall(s)),
        tuple(LIMIT.findall(s)),
        tuple(CITATION.findall(s)),
        p.mode,
        digest(p.body[start:]),
    )
