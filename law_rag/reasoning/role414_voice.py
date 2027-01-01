"""410. Align active, passive and nominal forms of the same modal act."""

from dataclasses import dataclass
import re
from .syntax322_korean import ACTOR
from .align304_forms import ACTION, particle
from .match366_frame import surface

# Each ending has one polarity within one modal family. No conversion from
# absence of duty to prohibition, or from permission to physical possibility.
END = {
    "active": (("할수있다", "할수없다"), ("하여야한다", "할의무가없다")),
    "passive": (("될수있다", "될수없다"), ("되어야한다", "될필요가없다")),
    "nominal": (("허용된다", "허용되지않는다"), ("의무가있다", "의무가없다")),
}
WHO = rf"(?P<actor>법원사무관등|{ACTOR})"
RECIPIENT = rf"(?:(?P<recipient>{ACTOR})에게)?"
WHAT = r"(?P<object>[가-힣]{2,22}?)"
ACT = rf"(?P<act>{ACTION}|열람|복사|반환|제공|신고|청구|변경|취소|통보|보관|소환|결정|선정|송부|경정|진술|조사|신문)"
GRAMMAR = {
    "active": WHO + "[은는이가]" + RECIPIENT + WHAT + "[을를]" + ACT,
    "passive": WHAT + "[이가은는]" + WHO + "에(?:의하여|의해)" + RECIPIENT + ACT,
    "nominal": WHO + "[은는이가]" + RECIPIENT + WHAT + "[을를]" + ACT + "할",
    "permit": WHO + "에게" + WHAT + "의" + ACT + "[이가은는]",
}
LIMIT = re.compile(
    r"오직|다만|않|아니|만을|에서도|항상|제외|또는|각각|및|하지|한하여|예외|한정|없|뿐|직접|언제나|반드시|다음날|이미|무조건|아직|부터|까지|제한|임의로|원칙적"
)
GUARD = re.compile(r"([가-힣]{3,34}(?:된|한|있는))경우(?:에는|에)?[,]?")


@dataclass(frozen=True)
class Act:
    guard: str
    actor: str
    recipient: str
    obj: str
    action: str
    family: str
    sign: bool


def modal(raw):
    s = surface(raw)
    if re.search(
        r"또는|및|때에는|경우에만|경우에도|예외|특히|하되|제외하고|함께|하지않|사정이|동시에",
        s,
    ):
        return
    guard = ""
    if m := GUARD.match(s):
        guard = m[1]
        if LIMIT.search(guard) or "경우" in guard:
            return
        s = s[m.end() :]
    for form, pattern in GRAMMAR.items():
        for i, ends in enumerate(END["nominal" if form == "permit" else form]):
            if (form == "permit" and i != 0) or (form == "nominal" and i != 1):
                continue
            for j, end in enumerate(ends):
                if not s.endswith(end):
                    continue
                m = re.fullmatch(pattern, s[: -len(end)])
                if not m:
                    continue
                obj = m["object"]
                if LIMIT.search(obj) or re.search(
                    r"에게|경우|때에|통하여|[가-힣]에서|[가-힣]과함께|다시|즉시|먼저|뒤에|기한내|다른사람|지체없이|의하여|에서|[을를은는]|하여|으로|하는|되는|하였|[만도]$",
                    obj,
                ):
                    continue
                return Act(
                    guard,
                    m["actor"],
                    m.groupdict().get("recipient") or "",
                    obj,
                    m["act"],
                    ("permission", "duty")[i],
                    not j,
                )


def render(a, form):
    """Round-trip probes use only existing role bindings."""
    guard = a.guard + " 경우에는 " if a.guard else ""
    who = a.actor + particle(a.actor, "은", "는")
    recipient = a.recipient + "에게 " if a.recipient else ""
    patient = a.obj + particle(a.obj, "을", "를")
    if form == "passive":
        stem = (
            a.obj
            + particle(a.obj, "이", "가")
            + " "
            + a.actor
            + "에 의하여 "
            + recipient
            + a.action
        )
    elif form == "nominal" and a.family == "permission":
        if a.recipient:
            return
        stem = (
            a.actor
            + "에게 "
            + a.obj
            + "의 "
            + a.action
            + particle(a.action, "이", "가")
            + " "
        )
    else:
        stem = (
            who
            + " "
            + recipient
            + patient
            + " "
            + a.action
            + ("할 " if form == "nominal" else "")
        )
    return guard + stem + END[form][int(a.family == "duty")][int(not a.sign)]
