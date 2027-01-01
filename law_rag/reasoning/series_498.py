"""493–498. Bind mistaken names, minor slips, time, place, defence and joint coverage."""

from .series import Court, Law, Effect, Rule

NAME = "성명모용으로인하여피고인의특정이잘못되었"
SLIP = "범행의(?:일시·장소등|일시|장소)의기재에사소한오기가발생한"
LIMIT = "경우(?:에는|에),?피고인의방어권을해하지않는범위내에서공소장의보정이"
PERSON = Effect(
    "designation",
    True,
    (
        Court(
            "p228951",
            "92도2554",
            "02cc199da95457093a565ca460ae6f7c7bca7987bfb2dc7b6ca99d65fa8aa2dc",
            "피고인표시를정정",
            (
                "인적사항의기재를정정하여",
                "피고인의표시를바로잡아야",
                "공소장을변경하는것이아니므로",
            ),
        ),
        Law("cpa.248.1", ("피고인으로지정한사람",)),
    ),
    "same_person_only",
)
DETAIL = Effect(
    "clerical",
    True,
    (
        Court(
            "p209243",
            "86도1547",
            "4cb17a1e24ba05352de735851c556fa3de9c131b3cd1b43f6caff6becbff2a1a",
            "공소장의사소한오류",
            ("사소한오류를바로잡기위하여", "공소장변경의절차를거칠필요없이정정"),
        ),
        Court(
            "p105206",
            "87도1801",
            "0709fef3fe3d3bcf983eacc4077bc01a591bb2b413bedb09473e717721c0a7a2",
            "오기된범죄시일",
            ("공소사실의동일성을해하지", "방어권행사에실질적인불이익"),
        ),
        Law("cpa.254.4", ("범죄의시일,장소와방법",)),
    ),
    "minor_slip_without_new_fact",
)


def correction(name, head, *items):
    return Rule(name, head + LIMIT, "허용된다", "허용되지않는다", items)


RULES = (
    correction("name", NAME + "을", PERSON),
    correction("slip", SLIP, DETAIL),
    # A general statement about either alternative needs support for each.
    correction("both_corrections", NAME + "거나" + SLIP, PERSON, DETAIL),
)
PROBES = tuple(
    (
        s + " 경우에 피고인의 방어권을 해하지 않는 범위 내에서 공소장의 보정이",
        "허용된다",
        "허용되지 않는다",
        "해하지않는",
        "해하는",
    )
    for s in (
        "성명모용으로 인하여 피고인의 특정이 잘못되었을",
        "범행의 장소의 기재에 사소한 오기가 발생한",
        "범행의 일시의 기재에 사소한 오기가 발생한",
    )
)
