"""318. Recover the surface predicate without discarding the rest of the sentence."""

from dataclasses import dataclass
import re
import unicodedata
from .align304_forms import ACTION, particle
from .exam_claims import ROLES

ACTOR = rf"(?:{ROLES}|항소법원|상고법원|원심법원|법정대리인|담당판사|상소법원|공무원|재판부)"
MENTION = re.compile(rf"({ACTOR})(에게는|에게|에의하여|으로부터|이|가|은|는|을|를|의)")
VOICE = re.compile(
    rf"(?P<obj>[가-힣]{{2,20}})[이가은는](?P<actor>{ACTOR})에(?:의하여|의해)(?P<act>{ACTION})(?P<end>될수있다|될수없다|되어야한다)"
)
NOMINAL = re.compile(
    rf"(?P<obj>[가-힣]{{2,20}})의(?P<act>{ACTION})[은는이가](?P<actor>{ACTOR})에게(?P<end>허용된다|허용되지않는다|허용되지아니한다)"
)
ENDINGS = {
    "될수있다": "할수있다",
    "될수없다": "할수없다",
    "되어야한다": "해야한다",
    "허용된다": "할수있다",
    "허용되지않는다": "할수없다",
    "허용되지아니한다": "할수없다",
}
# Avoid reordering clauses, negated verbs, restrictive particles and noun lists.
COMPLEX = re.compile(
    r"때|경우|한정|예외|한하여|이상|거나|없는한|또는|그리고|아니|않|반드시|오직|만이|서만|면|각각|[甲乙丙丁]"
)
SUBJECT = re.compile(rf"^({ACTOR})[이가](?=\s)")
OBJECT = re.compile(r"([가-힣0-9]{1,24})[을를](?=[가-힣])")


def compact(raw):
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", raw)).removesuffix(".")


def voice(raw):
    s = compact(raw)
    for regex, tag in ((NOMINAL, "nominal"), (VOICE, "passive")):
        m = regex.fullmatch(s)
        if not m:
            continue
        obj, actor = m["obj"], m["actor"]
        if (
            COMPLEX.search(obj)
            or MENTION.search(obj)
            or re.search("및|[을를]$|하는|되는|이라는", obj)
        ):
            break
        return (
            actor
            + particle(actor, "은", "는")
            + obj
            + particle(obj, "을", "를")
            + m["act"]
            + ENDINGS[m["end"]],
            tag,
        )
    m = SUBJECT.match(raw.strip())
    if (
        m
        and not COMPLEX.search(s)
        and not re.search("다만|원칙|특별|한해|것|[,.]|인정한|제출한", s)
    ):
        # A particle on the agent of an embedded verb is not the topic.
        if re.fullmatch(
            rf"({ACTOR})[이가][가-힣]{{2,20}}[을를]({ACTION})(?:할수있다|할수없다|해야한다|하여야한다)",
            s,
        ):
            return m[1] + particle(m[1], "은", "는") + s[len(m[1]) + 1 :], "particle"
    return s, "surface"


# Only paired inflections may be compared. Preserve lexical complements in the stem.
PREDICATES = {
    "permission": (
        ("할수있다", "할수있다고보아야한다"),
        ("할수없다", "할수없다고보아야한다"),
    ),
    "possibility": (("될수있다",), ("될수없다",)),
    "duty": (
        ("해야한다", "하여야한다", "할의무가있다", "하지않으면안된다"),
        (
            "할의무가없다",
            "하지않아도된다",
            "하여야하는것은아니다",
            "해야하는것은아니다",
        ),
    ),
    "required": (("되어야한다", "돼야한다"), ("될의무가없다",)),
    "need": (("할필요가있다",), ("할필요가없다", "할필요는없다")),
    "availability": (("수있다",), ("수없다",)),
    "existence": (("있다",), ("없다",)),
    "definition": (("의미한다", "뜻한다"), ("의미하지않는다", "의미하지아니한다")),
    "denotation": (("말한다",), ("말하지않는다",)),
    "method": (("에의한다",), ("에의하지않는다",)),
    "possession": (("가진다",), ("가지지않는다", "가지지아니한다")),
    "necessity": (("필요로한다",), ("필요로하지않는다", "필요로하지아니한다")),
    "lawfulness": (("적법하다", "적법이다"), ("위법하다", "위법이다")),
    "assertion": (("하는것이다",), ("하는것은아니다",)),
}
for action in (
    "취득",
    "상실",
    "회복",
    "제출",
    "교부",
    "지정",
    "송부",
    "심판",
    "진술",
    "선고",
    "신청",
    "보존",
    "발부",
    "청구",
    "송달",
    "반환",
    "철회",
    "취하",
    "치유",
    "적용",
    "정지",
    "허용",
    "인정",
    "유지",
    "완성",
    "면제",
    "해당",
    "성립",
    "발생",
    "한정",
    "기속",
    "이전",
    "이해",
    "구속",
    "배제",
    "산입",
    "취소",
    "중단",
    "소멸",
    "처리",
    "포함",
    "진행",
    "확정",
    "준용",
    "제한",
    "선임",
    "기각",
    "각하",
):
    PREDICATES[action + "_passive"] = (
        (action + "된다",),
        (action + "되지않는다", action + "되지아니한다"),
    )
    PREDICATES[action + "_active"] = (
        (action + "한다",),
        (action + "하지않는다", action + "하지아니한다"),
    )
for action in ("미치", "이르", "따르", "되"):
    end = {"미치": "미친다", "이르": "이른다", "따르": "따른다", "되": "된다"}[action]
    PREDICATES[action + "_verb"] = (
        (end,),
        (action + "지않는다", action + "지아니한다"),
    )
SUFFIXES = sorted(
    (
        (x, kind, i == 0)
        for kind, pair in PREDICATES.items()
        for i, forms in enumerate(pair)
        for x in forms
    ),
    key=lambda z: -len(z[0]),
)


@dataclass(frozen=True)
class Surface:
    stem: str
    mode: str
    sign: bool
    ending: str
    voice: str

    @property
    def text(self):
        return self.stem + self.ending


def read(raw):
    if not raw.strip() or len(raw) > 1200:
        return
    text, tag = voice(raw)
    if re.search(r"[?！？;]|(?:^|[.])다만|[①-⑳]", text):
        return
    for ending, mode, sign in SUFFIXES:
        if not text.endswith(ending):
            continue
        stem = text[: -len(ending)]
        if len(stem) < 6 or stem.endswith(
            (
                "아니할",
                "않을",
                "못할",
                "없을",
                "아닐",
                "아니",
                "않지",
                "없지",
                "아닐수가",
                "수는",
                "수도",
                "수밖에",
                "수있을",
                "수없을",
                "라고",
                "다고",
                "뿐만",
                "하여야만",
            )
        ):
            return
        if mode == "existence" and not stem.endswith(
            ("이", "가", "은", "는", "고", "어", "아")
        ):
            return
        if mode == "availability" and not (
            0xAC00 <= ord(stem[-1]) <= 0xD7A3 and (ord(stem[-1]) - 0xAC00) % 28 == 8
        ):
            return
        return Surface(stem, mode, sign, ending, tag)
