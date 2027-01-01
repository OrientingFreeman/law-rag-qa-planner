"""368. Expand Korean legal terminology for retrieval only."""

from dataclasses import dataclass
import re

from .match366_frame import surface
from .link334_search import grams

# Some terms overlap only in context. Never use these rewrites for proof.
FAMILIES = (
    ("송달", "전달", "교부"),
    ("익일", "다음날"),
    ("직권", "신청없이"),
    ("신청", "청구"),
    ("고지", "통지", "알려"),
    ("관할", "관할권"),
    ("주소", "주소지"),
    ("기각", "기각결정"),
    ("판시", "설시", "명시"),
    ("진정성립", "성립의진정"),
    ("증명", "입증"),
    ("범행현장부재", "알리바이"),
    ("위배", "위반"),
    ("피고인", "피고사건"),
    ("항소심", "항소법원"),
    ("불복", "이의신청"),
    ("심판", "재판"),
    ("상소기간", "상소할기간"),
    ("소송기록접수통지", "기록접수통지"),
    ("공소제기", "기소"),
    ("현행범", "현행범인"),
    ("증거조사", "증거를조사"),
    ("정지시키", "정지하", "정지되"),
    ("유효", "효력이있"),
    ("무효", "효력이없"),
)
NAMES = {name: family[0] for family in FAMILIES for name in family}
TERMS = re.compile("|".join(sorted(NAMES, key=lambda s: (-len(s), s))))
ACTOR = re.compile(
    "재판장|항소법원|법원|검사|피고인|피의자|변호인|피해자|법관|배심원|경찰관|증인"
)
GUARD = re.compile(
    r"다만|한하여|서만|에도불구하고|마다|즉시|직권|언제나|이내|이후|이전|없이|제외|\d+(?:일|월|년|회)"
)
EFFECT = re.compile(
    r"(?P<permission>할수|허용|금지)|(?P<duty>하여야|해야|의무|필요)|"
    r"(?P<validity>효력|무효|유효)|(?P<status>인정|해당|성립)|(?P<lawful>위법|적법)"
)


@dataclass(frozen=True)
class Features:
    words: frozenset
    roles: frozenset
    guards: frozenset
    effects: frozenset


def extract(raw):
    s = surface(raw)
    words = grams(s)
    for m in TERMS.finditer(s):
        words.add("@" + NAMES[m[0]])
    return Features(
        frozenset(words),
        frozenset(ACTOR.findall(s)),
        frozenset(GUARD.findall(s)),
        frozenset(m.lastgroup for m in EFFECT.finditer(s)),
    )
