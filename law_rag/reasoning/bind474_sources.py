"""472. A conditional relation requires both offenses as inputs, not conclusions."""

from .bind474_agency import check as report, grant
from .bind474_burden import check as bearer
from .split468_sources import check as reach, BLOCK, NO
from .scope450_reasons import section, passage
from .link402_cite import verify
from .link402_quote import constitution
from .match366_frame import digest, surface

PENAL = "형법제40조,제355조제2항,제356조"
# The later decision supplies the express old/new citation crosswalk.
# This is a check on the scope of the holdings, NOT a statute edition.
BANK = {
    "2010도13801": (
        3,
        "6a8280ca9aa44c4929e7d72b3985f899c88349ecfcfc223b39cec30a6dd82f2b",
        "상호저축은행법제12조제1항,제39조제4항제6호",
    ),
    "2012도2087": (
        2,
        "64e25b818facb7c2ef79df40c2d987ee7370a97869e63a4b8762d1341b8c68f2",
        "구상호저축은행법(2010.3.22.법률제10175호로개정되기전의것)제12조제1항,제39조제3항제4호의2(현행제39조제4항제6호참조)",
    ),
}
BOTH = "상호저축은행법위반죄와업무상배임죄가모두성립한경우"
IDEAL = "상상적경합관계에있"


def concurrence(idx, hits, x):
    paired = {}
    for h in hits:
        if h.lane not in ("issue", "summary"):
            continue
        data = section(idx, h)
        if not data:
            continue
        d, fields = data
        ref = d["ref"]
        if ref not in BANK:
            continue
        number, pin, context = BANK[ref]
        if number != h.number:
            continue
        citations = surface(fields["articles"].raw).removesuffix("/")
        note = surface(fields["summary"].raw)
        if (
            digest(d) != pin
            or citations != PENAL + "," + context
            or BOTH not in note
            or IDEAL not in note
        ):
            return BLOCK
        u = passage(
            h,
            d,
            fields,
            x.action,
            lambda s: "동일인대출한도초과대출행위" in s
            and "상호저축은행에손해" in s
            and BOTH in s
            and IDEAL in s,
        )
        status, refs = verify(idx, PENAL, d["day"], constitution)
        if not u:
            return BLOCK
        if not refs:
            return status, None, ()
        paired[ref] = (
            dict(u, assumed=BOTH, context=context, scope="relation_only"),
            *refs,
        )
    if paired.keys() != BANK.keys():
        return "missing_parallel_holding", None, ()
    return (
        "conditional_relation",
        x.value == "ideal",
        tuple(u for ref in sorted(paired) for u in paired[ref]),
    )


def support(idx, x, hits, generic):
    if x.subject in ("고소", "고소취소"):
        return [grant(idx, x)]
    if x.subject == "charge" or (x.subject == "absence" and not generic):
        return [bearer(idx, h, x) for h in hits]
    if generic:
        return [("review_disabled", None, ())]
    if x.subject == "lending":
        return [concurrence(idx, hits, x)]
    if x.subject == "ideal":
        return [reach(idx, h, x) for h in hits]
    if x.subject in ("unqualified", "고발"):
        return [report(idx, h, x) for h in hits]
    return [NO]
