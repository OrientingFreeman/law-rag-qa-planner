"""541–546. Bind subject, police act, direct exhibit, exclusion, later evidence boundary and reversal checks."""

import re
from dataclasses import replace

from .series import Court, Law, Rule, Effect, surface, digest, releases
from .integrated274_core import Query
from .integrated274_proof import validate

RULES = PROBES = ()
EXCLUDE = Law("cpa.308-2.0", ("적법한절차에따르지아니하고수집한증거는증거로할수없다",))
SAMPLE = Court(
    "p168439",
    "2012도13611",
    "3eed40bffafb33201afc3aebd923d3e9bc3bc0f52184fa1bbc139840fcf607fd",
    "강제연행",
    ("위법한채뇨요구", "소변검사시인서", "유죄인정의증거로삼을수없다"),
)
CARD = Court(
    "p168607",
    "2012도13607",
    "1495d11336133121acb7ee738da158b9c05a8cda82dfcb007038715bcdcdfe30",
    "매출전표",
    ("영장도없이", "거래명의자에관한정보", "증거능력은원칙적으로부정"),
)
# Full event chains with co-reference. No inference that a later warrant
# or release automatically dissipates the taint.
DRUG = (
    r"(?:[甲乙]의행동으로보아)?마약(?:을투약한것일지도모른다는취지의|투약)?제보를받고(?:출동한)?경찰관이(?P<actor>[甲乙])에게임의동행을요구하였으나거절하자(?P=actor)을영장없이(?:경찰서로)?강제연행하였다",
    r"연행된(?P=actor)은(?:경찰서에서)?(?:채뇨를위한)?‘?소변채취동의서’?에서명하고(?:그)?소변을제출하였는데,?(?:소변에대한)?(?:간이시약)?검사결과(?:메스암페타민에대한)?양성반응이검출되자(?:이를시인하는취지의)?소변검사시인서에서명하였(?:다|고,?경찰관은이를근거로체포의이유등을고지하고(?P=actor)을긴급체포하였다)",
)
BANK = (
    r"경찰관이(?:절도현장에떨어진)?매출전표를근거로(?:금융회사로부터)?거래명의자에대한정보를취득하기위해서는(?:법원의)?영장을발부받아야함에도불구하고영장없이(?:수사기관명의의)?공문서에의하여금융회사로부터(?P<actor>[甲乙])의인적사항등정보를제공받아확인한후,?(?P=actor)을(?:주거지에서)?긴급체포하였다",
)


def facts(q):
    # Later evidence never supplies a premise for a prior police act.
    sentences = surface(q.context).split(".")
    for key, pattern in (("urine", DRUG), ("transaction", BANK)):
        prefix = ".".join(sentences[: len(pattern)])
        rest = sentences[len(pattern) :]
        if any(
            not s.startswith(("이후", "이에", "甲은", "乙은"))
            or re.search("시인서|인적사항|취소|번복|사실과달리|무효", s)
            for s in rest
        ):
            continue
        m = re.fullmatch(r"\.".join(pattern), prefix)
        if not m:
            continue
        if any(a != m["actor"] for a in re.findall("[甲乙]", prefix)):
            continue
        label = "소변검사시인서" if key == "urine" else m["actor"] + "의인적사항등정보"
        if re.fullmatch(label + "는증거능력이(?:있다|없다)", surface(q.text)):
            return (
                key,
                surface(q.text).endswith("있다"),
                (SAMPLE if key == "urine" else CARD, EXCLUDE),
                "",
            )


CASES = (facts,)


def context(q, db, stage, strict=False):
    if db.day != q.day:
        raise ValueError("wrong day")
    if not q.context or q.hold or q.topic or q.goal:
        return "scope", None
    matched = [
        a
        for m in releases(stage)
        for parse in getattr(m, "CASES", ())
        if (a := parse(q))
    ]
    if len(matched) != 1:
        return "scope", None
    name, asserted, refs, scope = matched[0]
    if strict and scope:
        return "scope", None
    rule = Rule(name, "", "", "", (Effect(name, False, refs, scope),))
    p = rule.prove(replace(q, context=""), db, (surface(q.context), asserted))
    if not p:
        return "missing", None
    p.update(query=digest([q.text, q.context]), request=q.key)
    validate(q, p)
    return "proved", p


def verify_cases(db):
    pairs = (
        (
            "소변검사 시인서",
            "마약투약 제보를 받고 경찰관이 甲에게 임의동행을 요구하였으나 거절하자 甲을 영장 없이 강제연행하였다. 연행된 甲은 소변채취동의서에 서명하고 소변을 제출하였는데 검사결과 양성반응이 검출되자 소변검사 시인서에 서명하였다.",
            "감정서",
        ),
        (
            "乙의 인적사항 등 정보",
            "경찰관이 매출전표를 근거로 거래명의자에 대한 정보를 취득하기 위해서는 영장을 발부받아야 함에도 불구하고 영장 없이 공문서에 의하여 금융회사로부터 乙의 인적사항 등 정보를 제공받아 확인한 후 乙을 긴급체포하였다.",
            "진술서",
        ),
    )
    for label, raw, other in pairs:
        q = Query(label + "는 증거능력이 있다.", db.day, raw)
        for candidate, expected in (
            (q, False),
            (replace(q, text=q.text.replace("있다", "없다")), True),
            (replace(q, text=q.text.replace(label, other)), None),
            (replace(q, context=raw.replace("영장 없이", "영장을 받아")), None),
            (replace(q, context=""), None),
        ):
            p = context(candidate, db, 546)[1]
            if (p and p["truth"]) is not expected:
                raise ValueError("context drift")
    return 10
