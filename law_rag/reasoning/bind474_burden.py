"""470. Distinguish the risk of non-proof from production of defense evidence."""

import re
from .auto298_text import CITE
from .link402_cite import verify
from .link402_quote import constitution
from .route372_scope import statute
from .scope450_reasons import section, passage
from .match366_frame import surface, digest
from .split468_sources import NO, BLOCK

ISSUE = re.compile(
    r"형사재판(?:에서|에있어서)공소사실에대한(?:입증|거증|증명)책임의소재(?:및유죄의인정을위한증거의증명력정도)?"
)
RULE = re.compile(
    r"형사재판(?:에서|에있어서)(?:공소사실|공소된범죄사실|공소가제기된범죄사실)에대한(?:입증|거증|증명)책임은(검사|피고인)에게있는것이고"
    r"유죄의인정은법관으로하여금합리적인의심을할여지가없을정도로공소사실이진실한것이라는확신을가지게하는증명력을가진증거에의하여야하므로"
    r"그와같은증거가없다면설령피고인에게유죄의의심이간다하더라도피고인의이익으로판단할수밖에없다"
)


def provisions(idx, expected):
    units = []
    for key, text in expected.items():
        pair = statute(idx, key)
        if not pair or surface(pair[0]["text"]) != text:
            return ()
        units.append(pair[1])
    return tuple(units)


def absence(idx, x):
    # Explicit doctrinal choice. The court rule by itself does not decide
    # who must establish an independent affirmative defense.
    if (
        x.basis != ("charged_presence", "objective_burden", "majority")
        or idx.book.day < "2013-01-01"
    ):
        return ()
    laws = provisions(
        idx,
        {
            "cpa.254.4": "공소사실의기재는범죄의시일,장소와방법을명시하여사실을특정할수있도록하여야한다",
            "cpa.307.2": "범죄사실의인정은합리적인의심이없는정도의증명에이르러야한다",
        },
    )
    if not laws:
        return ()
    reading = dict(
        basis=x.basis,
        alternative="defense_indirect_fact",
        source="https://contents.kocw.or.kr/document/lec/2012/Hufs/JungHanJoong1/01.pdf#page=29",
    )
    # Conservative upper bound for a year-only publication date.
    return (
        *laws,
        dict(id="doctrine.alibi", day="2012-12-31", hash=digest(reading), **reading),
    )


def check(idx, h, x):
    if (
        x.action != "bearer"
        or x.subject not in ("charge", "absence")
        or h.lane not in ("issue", "summary")
    ):
        return NO
    data = section(idx, h)
    if not data:
        return NO
    d, fields = data
    if not ISSUE.fullmatch(surface(fields["issue"].raw)):
        return NO
    text = surface(fields["summary"].raw).replace(",", "")
    m = RULE.fullmatch(text)
    if not m:
        return NO
    u = passage(
        h, d, fields, x.action, lambda s: CITE.sub("", s).replace(",", "") == text
    )
    if not u:
        return BLOCK
    status, refs = verify(idx, fields["articles"].raw, d["day"], constitution)
    if not refs:
        return status, None, ()
    if x.subject == "absence":
        extra = absence(idx, x)
        if not extra:
            return BLOCK
        return "majority_application", x.value == m[1], (u, *refs, *extra)
    return "direct_burden", x.value == m[1], (u, *refs)
