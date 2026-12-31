"""321. Compare complete normalized structures, keeping the surface and binding."""

from dataclasses import dataclass
import re
from .exam_live import digest
from .syntax322_context import complete
from .syntax322_scope import structure
from .syntax322_korean import particle

# A punctual change of state, not an ongoing action or the expiry of a period.
# The source must state the consequence for the trigger without qualifications.
EVENT = re.compile(
    r"(?P<cause>[가-힣]{2,36})(?P<case>[이가])(?P<event>발생|소멸|성립|확정|개시|종료|완성|만료|해제|취소)"
    r"(?P<voice>한|하는|된|되는)(?:경우|때)(?P<scope>에는|에도|에(?!만|는|도))"
    r"(?P<actor>[가-힣]{2,20})(?P<subject>[은는이가])(?P<time>즉시|바로|지체없이)"
    r"(?P<ref>그)?(?P<object>[가-힣]{2,12}?)(?P<acc>[을를])"
    r"(?P<action>[가-힣]{2,8})(?P<ending>한다|하지않는다|하지아니한다|하는것은아니다)"
)
UNSAFE_EVENT = re.compile(
    "아니|않|다만|불구|경우|또는|한하|할때|할수|없는|예외|한정|제외|혹은|거나|그밖|다른|특별|반드시|다음|만을|만이|만은|이사건|위사건|[을를]$"
)


def transition(text, source):
    m = EVENT.fullmatch(text)
    if (
        not m
        or (source and m["scope"] == "에도")
        or m["ending"] == "하는것은아니다"
        and source
    ):
        return
    cause, actor, obj, action = m["cause"], m["actor"], m["object"], m["action"]
    if action not in (
        "상실",
        "취득",
        "회복",
        "유지",
        "반환",
        "제출",
        "교부",
        "송부",
        "청구",
        "취하",
        "보존",
        "철회",
        "선임",
        "지정",
        "신청",
        "송달",
    ) or any(UNSAFE_EVENT.search(term) for term in (cause, actor, obj, action)):
        return
    if (
        m["case"] != particle(cause, "이", "가")
        or m["acc"] != particle(obj, "을", "를")
        or m["subject"]
        not in (particle(actor, "은", "는"), particle(actor, "이", "가"))
    ):
        return
    # Resolve an attributive pronoun only for an inherent legal property of
    # the grammatical subject. Other objects must agree literally.
    if (m["ref"] or m["ending"] == "하는것은아니다") and (
        obj not in ("효력", "자격", "지위", "권한", "권리")
        or action not in ("취득", "상실", "회복", "유지")
    ):
        return
    return (
        "event",
        cause,
        m["event"],
        m["voice"] in ("된", "되는"),
        actor,
        m["time"],
        obj,
        action,
    ), m["ending"] == "한다"


@dataclass(frozen=True)
class Reading:
    bound: object
    syntax: object
    key: tuple
    sign: bool

    def trace(self):
        return dict(
            binding=self.bound.trace(),
            syntax=self.syntax.trace(),
            form=self.key[0] if self.key else "",
            key=digest(self.key),
            sign=self.sign,
        )


def analyze(q, *, source=False):
    bound = complete(q)
    if not bound:
        return None, "scope"
    parsed = structure(bound.text)
    if not parsed:
        return None, "parse"
    x = parsed.surface
    key, sign = (), x.sign
    if bound.kind in ("direct", "category"):
        event = transition(x.text, source)
        if event:
            key, sign = event
        elif parsed.safe:
            key = ("predicate", *parsed.key)
        elif (
            x.mode == "되_verb"
            and x.stem.endswith(
                ("대상이", "사유가", "요건이", "주체가", "객체가", "범위가")
            )
            and not parsed.marks
        ):
            # Category projections require the complete, affirmative literal.
            if x.sign and re.fullmatch(r"[가-힣]{6,160}", x.stem):
                key = ("category", x.text)
    return Reading(bound, parsed, key, sign), "ready" if key else "review"
