"""449. Extract express permissions without reasoning from missing legislation."""

import re
from .effect438_forms import Effect, formula, surface, pair
from .scope450_reasons import section, passage
from .link402_cite import verify
from .link402_quote import constitution
from .route372_rank import provisions
from .syntax322_index import usable
from .route372_scope import statute

GENERAL = re.compile(
    r"(?:「형사소송법」|형사소송법)에대리에관한명문(?:의)?규정이(?:없더라도|없어도),?소송행위의대리는(허용된다|허용되지않는다)"
)
TERMS = (
    r"(?:고소|고발|고소취소|재정신청|상소|항소|상고|재심청구|이의신청|항고|증거신청)"
)
SINGLE = re.compile(
    rf"({TERMS})(은|는)대리인(?:으로하여금하게할|에의하여할|을통하여할)수(있다|없다)"
)
NOUN = re.compile(rf"({TERMS})의대리는(허용된다|허용되지않는다)")
JOINT = re.compile(rf"({TERMS})또는그취소는대리인으로하여금하게할수있다")
JOINDER = "재정신청은대리인에의하여할수있으며공동신청권자중1인의신청은그전원을위하여효력을발생한다"


def read(raw):
    s = surface(raw)
    if m := GENERAL.fullmatch(s):
        return formula(
            "silence",
            Effect(
                "대리에관한명문규정없음",
                "general_agency",
                m[1] == "허용된다",
                "소송행위의대리명문의규정",
            ),
        )
    if m := NOUN.fullmatch(s):
        term, value = m[1], m[2] == "허용된다"
    elif (m := SINGLE.fullmatch(s)) and m[2] == pair(m[1])[0]:
        term, value = m[1], m[3] == "있다"
    else:
        return
    return formula("delegation", Effect(term, "express_agency", value, term + "대리인"))


def express(idx, x):
    for k, row in sorted(provisions(idx)):
        if not k.startswith("cpa.") or not usable(row):
            continue
        s = surface(row["text"])
        if m := JOINT.fullmatch(s):
            grants = {m[1], m[1] + "취소"}
        elif s == JOINDER:
            grants = {"재정신청"}
        elif (m := SINGLE.fullmatch(s)) and pair(m[1])[0] == m[2]:
            if x.guard == m[1] and (pairing := statute(idx, k)):
                yield "explicit", x.positive == (m[3] == "있다"), (
                    dict(pairing[1], term=x.guard),
                )
            continue
        else:
            continue
        if x.guard in grants and (pairing := statute(idx, k)):
            yield "explicit", x.positive, (dict(pairing[1], term=x.guard),)


def silence(idx, h, x):
    data = section(idx, h)
    if not data:
        return "unavailable", None, ()
    d, fields = data
    issue = surface(fields["issue"].raw)
    if issue != "명문의규정이없는경우소송행위의대리허용여부":
        return "different_scope", None, ()
    note = surface(fields["summary"].raw)
    m = GENERAL.fullmatch(note)
    if not m:
        return "restriction", None, ()
    u = passage(h, d, fields, x.action, lambda s: s == note)
    if not u:
        return "restriction", None, ()
    state, units = verify(idx, fields["articles"].raw, d["day"], constitution)
    if not units:
        return state, None, ()
    return "express_principle", x.positive == (m[1] == "허용된다"), (u, *units)
