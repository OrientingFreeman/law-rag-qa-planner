"""505–510. Check venue direction, reassignment, joinder discretion, treatment filing and both destinations."""

from dataclasses import dataclass, asdict
from .series import Rule, Effect, Law, Court, digest


@dataclass(frozen=True)
class Review:
    """Dated, manually reviewed external proposition, never a local case hit."""

    url: str
    ref: str
    day: str
    premise: str
    effect: str

    def bind(self, db):
        if self.day <= db.day and self.url.startswith("https://www.law.go.kr/"):
            return dict(
                id="review." + self.ref, hash=digest(asdict(self)), **asdict(self)
            )


TRANSFER = Court(
    "p169091",
    "2013도1658",
    "6cac49c14f4cebdd8ec33dfb32a304ed05aec0aa94bd862445db0ff36107686d",
    "재배당",
    (
        "반대의경우",
        "단독판사관할사건으로변경된경우",
        "재배당사유로규정하고있지아니하다",
    ),
)
HEAR = Court(
    "p169091",
    "2013도1658",
    "6cac49c14f4cebdd8ec33dfb32a304ed05aec0aa94bd862445db0ff36107686d",
    "단독판사관할사건",
    ("실체에들어가심판하였어야", "재배당할수는없다"),
)
JOINT = Law(
    "rules.4-2.1", ("관련항소사건", "고등법원은결정으로", "병합하여심리할수있다")
)
CARE = Review(
    "https://www.law.go.kr/LSW/precInfoP.do?precSeq=140872",
    "2009도6946·2009감도24",
    "2009-11-12",
    "timely treatment claim in panel appeal from single judge",
    "treatment to high court, criminal case follows",
)
HEAD = "단독판사관할피고사건의항소사건이지방법원합의부에계속중일때(?:변론종결전에)?치료감호가청구된경우,?"


def venue(subject, *roles):
    return Rule(
        "venue_" + "_".join(roles),
        HEAD + subject + "의관할법원은",
        "고등법원이다",
        "지방법원합의부이다",
        tuple(Effect(role, True, (CARE,), "timely_request") for role in roles),
        end="2015-12-31",
    )


RULES = (
    Rule(
        "reverse_transfer",
        "합의부관할사건에관하여단독판사관할사건으로죄명과적용법조를변경하는공소장변경허가신청서가제출되면합의부는착오배당을이유로사건을단독판사에게",
        "이송하여야한다|이송해야한다",
        "이송할수없다",
        (
            Effect(
                "transfer",
                False,
                (
                    TRANSFER,
                    HEAR,
                    Law("cpa.8.2", ("단독판사의관할사건이공소장변경에의하여합의부",)),
                ),
                "application_only",
            ),
        ),
    ),
    # Power of joinder does not answer whether an application must be dismissed.
    Rule(
        "joinder",
        "사물관할을달리하는관련항소사건이고등법원과지방법원본원합의부에계속된경우고등법원은결정으로사건을",
        "병합하여심리할수있다",
        "병합하여심리할수없다",
        (Effect("discretion", True, (JOINT,)),),
    ),
    venue("치료감호사건", "treatment"),
    venue("피고사건", "criminal"),
    venue("치료감호사건과피고사건", "treatment", "criminal"),
)
PROBES = (
    (
        "합의부 관할사건에 관하여 단독판사 관할사건으로 죄명과 적용법조를 변경하는 공소장변경허가신청서가 제출되면 합의부는 착오배당을 이유로 사건을 단독판사에게",
        "이송해야 한다",
        "이송할 수 없다",
        "착오배당",
        "관할이전",
    ),
    (
        "사물관할을 달리하는 관련 항소사건이 고등법원과 지방법원 본원 합의부에 계속된 경우 고등법원은 결정으로 사건을",
        "병합하여 심리할 수 있다",
        "병합하여 심리할 수 없다",
        "항소사건",
        "상고사건",
    ),
    *(
        (
            "단독판사 관할 피고사건의 항소사건이 지방법원 합의부에 계속 중일 때 변론종결 전에 치료감호가 청구된 경우 "
            + role
            + "의 관할법원은",
            "고등법원이다",
            "지방법원 합의부이다",
            "종결전",
            "종결후",
        )
        for role in ("치료감호사건", "피고사건")
    ),
)
