"""364. Normalize only within full constructions. Do not treat omissions as negation."""

import re
from .match366_frame import Effect, Frame, single, surface

PARTY = r"(?:검사|피고인|변호인|피의자|법정대리인|고소인|피해자|대리인)"
PERMISSION = {"있다": "yes", "없다": "no"}
REQUEST = re.compile(
    rf"(?P<who>{PARTY}(?:,{PARTY})*(?:또는|,){PARTY})[은는]"
    r"(?P<recipient>법원|검사)에대하여(?P<object>[가-힣]{2,16}의(?:지정|변경|취소))을"
    r"(?P<act>신청|청구)할수(?:있다\.이경우(?:당해|이)|있으며,이)"
    r"(?P=act)에관한(?P=recipient)의결정에대하여는불복할수(있다|없다)"
)
ATTEND = re.compile(
    r"(?:(?P<front>(?:공판준비|공판|심문|심리|변론|증거조사|선고)기일)에)?법원은필요하다고인정하는(?:경우|때에는)"
    r"(?P<party>피고인|증인|감정인)을소환할수있으며,(?P=party)[은는]법원의소환이없는때에도"
    r"(?:(?P<back>(?:공판준비|공판|심문|심리|변론|증거조사|선고)기일)에)?출석할수(있다|없다)"
)
ORIGIN = re.compile(
    r"항소법원이피고인에게소송기록접수통지를함에있어(?P<count>[2-9])회에걸쳐그통지서를"
    r"송달(?:한경우|하였다고하더라도),?항소이유서제출기간의기산일은"
    r"(최초|최후)송달의효력이발생한날의다음날부터(?:이다|라고보아야한다)"
)
SPLIT = re.compile(
    r"(?P<offense>포괄일죄|계속범)의관계에있는범행일부에관하여(?P<order>약식명령|판결)이"
    r"확정(?:되었다면|된경우),?(?:그)?(?P=order)의(?P<point>발령시|확정시|선고시)를기준으로하여"
    r"그전의범행에대하여는(?P<result>면소|무죄|유죄)(?:의)?판결을(?:하여야)?하고,?"
    r"그이후의범행에대(?:하여서|해서)만(?:일|1)개의범죄로처벌(하여야한다|하여야할것이다|해야한다|할필요가없다)"
)


def parse(raw, *, authority=False):
    s = surface(raw)
    if re.search(r"^(?:다만|예외적으로|언제나|항상|다음날부터|무조건|원칙적으로)", s):
        return
    if m := REQUEST.fullmatch(s):
        parties = tuple(sorted(re.split(",|또는", m["who"])))
        if len(set(parties)) != len(parties):
            return
        if authority and "또는" not in m["who"]:
            return
        return Frame(
            "request",
            m["recipient"],
            (
                Effect(parties, "", m["object"] + m["act"], "permission", "yes"),
                Effect(
                    (), m["act"] + "에관한결정", "불복", "permission", PERMISSION[m[5]]
                ),
            ),
        )
    if m := ATTEND.fullmatch(s):
        if bool(m["front"]) == bool(m["back"]):
            return
        return Frame(
            "attendance",
            m["front"] or m["back"],
            (
                Effect(
                    ("법원",),
                    "필요하다고인정",
                    m["party"] + "소환",
                    "permission",
                    "yes",
                ),
                Effect(
                    (m["party"],),
                    "소환없는때에도",
                    "출석",
                    "permission",
                    PERMISSION[m[4]],
                ),
            ),
        )
    citation = "형사소송법제361조의2제1항에따라"
    if not authority or s.startswith(citation):
        if m := ORIGIN.fullmatch(s.removeprefix(citation)):
            return Frame(
                "service_clock",
                "항소이유서제출기간",
                (
                    Effect(
                        ("항소법원", "피고인"),
                        "기록접수통지" + m[1] + "회",
                        "송달효력발생익일",
                        "origin",
                        "first" if m[2] == "최초" else "last",
                    ),
                ),
            )
    if m := SPLIT.fullmatch(s):
        return Frame(
            "temporal_split",
            m["offense"] + m["order"] + "확정" + m["point"],
            (
                Effect((), "전", m["result"] + "판결", "duty", "yes"),
                Effect(
                    (),
                    "이후만",
                    "1죄처벌",
                    "duty",
                    "no" if m[5] == "할필요가없다" else "yes",
                ),
            ),
        )
    # The remaining normalization affects only the terminal modality.
    for old, new in (
        ("하지아니한다", "하지않는다"),
        ("미치지아니한다", "미치지않는다"),
        ("해야한다", "하여야한다"),
    ):
        if s.endswith(old):
            s = s[: -len(old)] + new
            break
    return single(s)
