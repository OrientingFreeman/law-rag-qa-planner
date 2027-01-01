"""553–558. Check eligibility, first instance omission, notice, time, preference and express waiver."""

from .series import Rule, Effect, Court, Law, surface
from .integrated274_core import Query
from .series import Reader

VERIFY = Law("jury.8.1", ("국민참여재판을원하는지", "반드시확인하여야한다"))
LIMIT = Law("jury.8.4", ("의사",))
ADVICE = Court(
    "p163543",
    "2012도1225",
    "b1d5af3ef2e30508fb7a356f4a1b3306338d1c35cfebe9c9fd44146820de49d9",
    "하자가치유되기위한요건",
    ("충분한안내", "숙고할수있는상당한시간", "사전에부여"),
)
CHOICE = Court(
    "p164176",
    "2011도15484",
    "2067c704b2bb6f89ef62f911b263f092630539e3a232fe95d6a363e420de9e2c",
    "하자가치유되기위한요건",
    (
        "국민참여재판을원하지아니한다고하면서",
        "문제삼지아니할의사를명백히표시",
        "하자가치유",
    ),
)
FOLLOW = Court(
    "p170795",
    "2012도13896",
    "cf0210d3b3aea018d0826cc4ed70959fea32f79ca27fcb7ceac81b0e26d9e68e",
    "하자가치유되기위한요건",
    ("희망여부", "상당한시간", "문제삼지아니할의사"),
)
HEAD = "제1심법원이(?:「국민의형사재판참여에관한법률」상)?국민참여재판대상(?:인)?사건의피고인에게국민참여재판을원하는지확인하지아니한채통상의공판절차에따라재판을진행하여유죄를인정하였더라도,?"
APPEAL = "항소심에서피고인에게국민참여재판에관하여충분히안내하고그희망여부에관하여숙고할수있는상당한시간을부여하였으며,?피고인도그에따라숙고한후"
REFUSAL = "국민참여재판을원하지않는다고하면서"
WAIVER = (
    "제1심의절차적위법을문제삼지않겠다는의사를명백히밝혔다면제1심의공판절차상하자는"
)
RULES = (
    Rule(
        "ask_preference",
        "법원은대상사건의피고인에게국민참여재판을원하는지",
        "확인하여야한다",
        "확인할필요가없다",
        (Effect("check", True, (VERIFY,)),),
    ),
    Rule(
        "cure",
        HEAD + APPEAL + REFUSAL + WAIVER,
        "치유된다",
        "치유되지않는다",
        (Effect("cure", True, (VERIFY, LIMIT, ADVICE, CHOICE, FOLLOW)),),
    ),
)
TEST = (
    (HEAD + APPEAL + REFUSAL + WAIVER)
    .replace("(?:「국민의형사재판참여에관한법률」상)?", "")
    .replace("(?:인)?", "인")
    .replace(",?", ",")
)
PROBES = (
    (
        "법원은 대상사건의 피고인에게 국민참여재판을 원하는지",
        "확인하여야 한다",
        "확인할 필요가 없다",
        "피고인",
        "검사",
    ),
    (TEST, "치유된다", "치유되지 않는다", "상당한시간", "짧은시간"),
)


def verify_cases(db):
    r = Reader(db, 558)
    for part in (
        REFUSAL,
        "충분히안내하고",
        "숙고할수있는상당한시간을부여하였으며,",
        "명백히",
    ):
        q = Query(TEST.replace(part, "") + "치유된다", db.day)
        if r.evaluate(q)[-1]:
            raise ValueError("unproved jury preference")
    return 4
