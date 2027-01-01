"""433. Reversible duty projections with explicit agent, object and scope."""

from dataclasses import dataclass
from .dep384_logic import Formula
from .match366_frame import surface


@dataclass(frozen=True)
class Effect:
    guard: str
    action: str
    positive: bool
    query: str


def formula(kind, *effects):
    return Formula("and", tuple(effects), kind)


AGENTS = ("법원", "재판장", "검사", "피고인", "변호인", "항소법원", "법원사무관등")
OBJECTS = (
    "판결서",
    "결정서",
    "항소이유서",
    "답변서",
    "통지서",
    "공소장부본",
    "소환장",
    "영장",
    "공판조서",
    "소송기록",
    "판결서등본",
    "공판준비기일",
)
ACTIONS = ("제출", "발송", "송달", "작성", "지정", "교부", "보존", "통지")


def pair(s):
    return ("은", "을", "이") if (ord(s[-1]) - 0xAC00) % 28 else ("는", "를", "가")


def variants(agent, obj, verb):
    topic = pair(agent)[0]
    _, acc, sub = pair(obj)
    active = agent + topic + obj + acc + verb
    passive = obj + sub + agent + "에의하여" + verb
    noun = agent + "의" + obj + verb
    return (
        (
            active + "하여야한다",
            active + "해야한다",
            passive + "되어야한다",
            noun + "은의무이다" if pair(verb)[0] == "은" else noun + "는의무이다",
        ),
        (
            active + "할필요가없다",
            active + "할의무가없다",
            passive + "될필요가없다",
            noun + pair(verb)[0] + "의무가아니다",
        ),
    )


def vocabulary():
    out = {}
    for a in AGENTS:
        for o in OBJECTS:
            for v in ACTIONS:
                yes, no = variants(a, o, v)
                for value, forms in ((True, yes), (False, no)):
                    for raw in forms:
                        out[raw] = Effect(a, o + ":" + v, value, yes[0])
    return out


FORMS = vocabulary()


def read(raw):
    x = FORMS.get(surface(raw))
    if x:
        return formula("voice", x)
