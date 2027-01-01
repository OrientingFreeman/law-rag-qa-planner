"""463. Distinguish boundary collisions from genuine restrictions."""

import re
from dataclasses import dataclass
from .match366_frame import surface
from .guard456_logic import UNSAFE

LAW = re.compile(r"「([가-힣]{1,30}법(?:률)?)」")
LIMIT = re.compile(
    "다만|예외|불구|제외|한하여|한정|경우에만|때에만|원칙적|무조건|언제나|반드시"
)
HARD = re.compile(r"[“”‘’'\"!?;]|(?:^[단],)|각호|전항|전조|이사건|준용")
BOUNDARY = re.compile("(?<=약식명령에대)한(?=정식재판청구)")
ALIBI = re.compile(r"(?<=범행현장부재)\(alibi\)")
PERSON = re.compile("[甲乙丙丁]")
COURT = re.compile(r"[A-Z](?=(?:지방|고등)법원)")


@dataclass(frozen=True)
class Scope:
    text: str
    labels: tuple
    laws: tuple
    cues: tuple
    stop: str


def inspect(raw):
    s = surface(raw)
    labels = tuple(m[0] for m in PERSON.finditer(s))
    laws = tuple(LAW.findall(s))
    cues = set()
    if labels:
        cues.add("people")
    if laws:
        cues.add("law_name")
    if COURT.search(s):
        cues.add("court")
    if ALIBI.search(s):
        cues.add("alibi_gloss")
    if BOUNDARY.search(s):
        cues.add("word_boundary")
    if "뿐만아니라" in s:
        cues.add("shared_predicate")
    if re.search("또는|거나", s):
        cues.add("alternative")
    if "더라도" in s:
        cues.add("concession")
    # Mask only when classifying markers. All application rules consume the
    # full proposition, never a version stripped of a constraint.
    masked = BOUNDARY.sub("_", s)
    masked = ALIBI.sub("", masked)
    masked = COURT.sub("_", LAW.sub(r"\1", masked))
    masked = PERSON.sub("_", masked).replace("뿐만아니라", "_")
    stop = ""
    if not s or len(s) > 750 or HARD.search(s):
        stop = "unsafe"
    elif LIMIT.search(masked):
        stop = "restriction"
    elif UNSAFE.search(masked) or re.search(r"[「」()]", masked):
        stop = "unresolved_marker"
    return Scope(s, labels, laws, tuple(sorted(cues)), stop)
