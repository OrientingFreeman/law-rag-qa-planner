"""529–534. Classify judge replacement, joinder, competing retrials, revocation, referral and juror change."""

from .series import Rule, Effect, Law
from .series_510 import Review

REFERRAL = Review(
    "https://www.law.go.kr/법령/헌법재판소법/제42조",
    "헌법재판소법42.1",
    "2011-04-05",
    "court referral, urgent nonfinal proceedings reserved",
    "stay until decision",
)
# Classify the triggering event only. A later renewal after a stay (Rule
# 143) is not a basis for treating all renewals as initial suspensions.
EVENTS = (
    (
        "judge",
        "법관의경질은",
        False,
        (Law("cpa.301.0", ("판사의경질", "갱신하여야한다", "선고만을하는경우")),),
        "judge_after_opening",
    ),
    (
        "joinder",
        "병합심리신청은",
        True,
        (
            Law(
                "rules.7.0",
                (
                    "토지관할의병합심리신청",
                    "소송절차를정지하여야한다",
                    "급속을요하는경우",
                ),
            ),
        ),
        "territorial_default",
    ),
    (
        "retrial",
        "재심청구의경합은",
        True,
        tuple(
            Law(
                "rules.169." + i,
                (kind + "기각", "각각재심의청구", "소송절차를정지하여야한다"),
            )
            for i, kind in (("1", "항소"), ("2", "상고"))
        ),
        "concurrent_review_only",
    ),
    (
        "summary",
        "간이공판절차의취소는",
        False,
        (
            Law("cpa.286-2.0", ("간이공판절차",)),
            Law("cpa.286-3.0", ("그결정을취소하여야한다",)),
            Law("cpa.301-2.0", ("제286조의2", "갱신하여야한다", "이의가없는때")),
        ),
        "renewal_not_stay",
    ),
    ("referral", "위헌법률심판의제청은", True, (REFERRAL,), "judicial_referral"),
    (
        "juror",
        "공판절차개시후새로운배심원의참여는",
        False,
        (
            Law(
                "jury.45.1",
                ("절차가개시된후", "배심원또는예비배심원", "갱신하여야한다"),
            ),
        ),
        "renewal_not_stay",
    ),
)
RULES = tuple(
    Rule(
        "stay_" + name,
        event + "공판절차의정지사유에",
        "해당한다",
        "해당하지않는다|해당하지아니한다",
        (Effect("suspension", stay, refs, scope),),
    )
    for name, event, stay, refs, scope in EVENTS
)
PROBES = tuple(
    (
        event + " 공판절차의 정지사유에",
        "해당한다",
        "해당하지 아니한다",
        "공판절차의정지",
        "형집행의정지",
    )
    for _, event, *_ in EVENTS
)
