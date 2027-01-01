"""499–504. Distinguish requests, judicial initiative, alternative readings, period, destination and notice."""

from .series import Law, Effect, Rule

SUSPECT = (
    Law("cpa.214-2.1", ("적부심사를청구할수있다",)),
    Law("cpa.214-2.4", ("제1항의청구를받은법원", "피의자의석방")),
    Law("cpa.214-2.5", ("보증금의납입을조건으로", "석방을명할수있다", "다만,")),
)
ACCUSED = (
    Law("cpa.94.0", ("피고인의보석을청구할수있다",)),
    Law("cpa.96.0", ("직권또는제94조", "청구에의하여")),
)
OPEN = Law(
    "cpa.285.0",
    (
        "공소사실·죄명및적용법조를낭독하여야한다",
        "필요하다고인정하는때",
        "요지를진술하게할수있다",
    ),
)
NOTICE = Law("cpa.324.0", ("형을선고하는경우", "상소할기간과상소할법원", "피고인에게"))
SENTENCE = Law("cpa.321.1", ("형의면제또는선고유예의경우외에는", "형을선고하여야한다"))


def notify(item):
    return Effect(item, True, (NOTICE, SENTENCE), "ordinary_sentence_85_1")


PERIOD = notify("period")
DEST = notify("appeal_court")


def duty(name, subject, *effects):
    return Rule(
        name,
        "유죄판결을선고하는경우(?:에|에는),?재판장은" + subject + "피고인에게",
        "고지해야한다|고지하여야한다",
        "고지할필요가없다",
        effects,
    )


RULES = (
    Rule(
        "bail_route",
        "피의자에대한보석도당사자의청구에의하는것이라는점에서피고인에대한보석절차와",
        "동일하다",
        "동일하지않다",
        (Effect("request_right", False, SUSPECT + ACCUSED, "review_not_bail_request"),),
    ),
    Rule(
        "skip_opening",
        "재판장은피고인또는변호인의동의(?:하에|로)공판정에서의검사의공소장낭독또는공소요지진술을",
        "생략할수있다",
        "생략할수없다",
        (Effect("waive_both", False, (OPEN,), "consent_alone"),),
    ),
    duty("period", "상소기간을", PERIOD),
    duty("destination", "상소할법원을", DEST),
    duty("combined_notice", "상소기간뿐만아니라상소할법원을", PERIOD, DEST),
)
PROBES = (
    (
        "피의자에 대한 보석도 당사자의 청구에 의하는 것이라는 점에서 피고인에 대한 보석절차와",
        "동일하다",
        "동일하지 않다",
        "피의자",
        "수형자",
    ),
    (
        "재판장은 피고인 또는 변호인의 동의로 공판정에서의 검사의 공소장 낭독 또는 공소요지 진술을",
        "생략할 수 있다",
        "생략할 수 없다",
        "재판장은",
        "검사는",
    ),
    *(
        (
            "유죄판결을 선고하는 경우에는 재판장은 " + item + " 피고인에게",
            "고지하여야 한다",
            "고지할 필요가 없다",
            "유죄",
            "무죄",
        )
        for item in ("상소기간을", "상소할 법원을")
    ),
)
