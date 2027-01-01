"""411. Never infer the converse of a prerequisite or the opposite legal status."""

from dataclasses import dataclass
import re
from .match366_frame import surface
from .syntax322_korean import ACTOR
from .dep384_logic import Formula
from .role414_voice import modal


@dataclass(frozen=True)
class Test:
    scope: tuple
    conclusion: str
    element: str
    direction: str
    sign: bool


PASSIVE = re.compile(
    r"(?P<act>[가-힣]{3,20}행위)[이가](?P<cause>[가-힣]{2,10})(?:으)?로인하여행하여진경우,?"
    r"그행위[가이](?P<effect>[가-힣]{2,9})(?:으)?로되기위하여(?:서)?는"
    r"(?:그)?(?P=cause)[가이](?P<element>[가-힣]{4,50}사유로)(?:인하여)?발생하였을것이"
    r"(?P<need>요구된다|요구되지않는다)"
)
BLOCK = re.compile(
    r"경우에만|한하여|한정|다만|불구|오직|반드시|제외|위와|다음날|원칙적|예외|이사건|단지|무조건|경우에도|언제나|더라도|이유만으로|아니면|수있다|충분|다른사정"
)
# An explicit actor, an event and a definite procedure are mandatory.
PART = rf"(?P<agent>[가-힣·]{{2,34}}?(?:{ACTOR}))[이가](?P<context>그사건의|해당사건의|다시)?(?P<process>[가-힣]{{2,10}})에(?P<verb>관여|참여|참가|개입)"
CLASSIFY = re.compile(
    PART + r"한경우(?:는|에는),?(?P<quality>위법|부적법|무효)한(?P=process)에해당한다"
)
INSUFFICIENT = re.compile(
    PART
    + r"하였다는사정만으로(?:바로)?그(?P=process)[이가](?P<quality>위법|부적법|무효)하다고볼수(?:는)?없다"
)


def event(m):
    return (m["agent"], m["context"] or "", m["process"], m["verb"])


def condition(raw):
    s = surface(raw)
    if BLOCK.search(s):
        return
    if m := PASSIVE.fullmatch(s):
        if "또는" in m["act"] + m["cause"] or "거나" in m["element"]:
            return
        return Test(
            (m["act"], m["cause"]),
            m["effect"],
            m["element"],
            "necessary",
            m["need"] == "요구된다",
        )
    for pattern, sign in ((CLASSIFY, True), (INSUFFICIENT, False)):
        if m := pattern.fullmatch(s):
            if re.search(
                r"또는|거나|및|항상|아닌|아니|다른|추가|특별|이외|뿐|위법|불법|직접|경우",
                m["agent"],
            ):
                return
            # A categorical classification asserts sufficiency. "A is lawful"
            # and "A is not unlawful" do not express that relation.
            return Test(event(m), m["quality"], "", "sufficient", sign)


def read(raw):
    if not raw.strip() or len(raw) > 1200:
        return
    if a := modal(raw):
        return Formula("and", (a,), "modal")
    if t := condition(raw):
        return Formula("and", (t,), t.direction)
