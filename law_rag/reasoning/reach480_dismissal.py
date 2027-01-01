"""477. An unsuccessful challenge is not itself a new merits hearing."""

from .bind474_burden import provisions
from .reach480_order import holding, BLOCK, NO

DISMISSAL = "08a6cabff99fceb125369fa8f45adec4198dd6bec8ac904290c68fcace7f8d2c"
ROUTE = {
    "cpa.361-4.1": "항소인이나변호인이전조제1항의기간내에항소이유서를제출하지아니한때에는결정으로항소를기각하여야한다.단,직권조사사유가있거나항소장에항소이유의기재가있는때에는예외로한다",
    "cpa.361-4.2": "전항의결정에대하여는즉시항고를할수있다",
    "cpa.371.0": "제2심판결에대하여불복이있으면대법원에상고할수있다",
}
REJECT = {
    "상고": {
        "cpa.391.0": "상고이유가있는때에는판결로써원심판결을파기하여야한다",
        "cpa.396.1": "상고법원은원심판결을파기한경우에그소송기록과원심법원과제1심법원이조사한증거에의하여판결하기충분하다고인정한때에는피고사건에대하여직접판결을할수있다",
    },
    "즉시항고": {
        "cpa.414.1": "항고를이유없다고인정한때에는결정으로항고를기각하여야한다"
    },
}


def dismissal(idx, hits, x):
    laws = provisions(idx, ROUTE)
    if not laws:
        return BLOCK
    if x.action == "remedy":
        if x.basis not in (("상고",), ("즉시항고",)):
            return NO
        return "decision_route", (x.value == "yes") == (x.basis == ("즉시항고",)), laws
    if x.action != "boundary":
        return NO
    # Accept only a stated rejection. No correction of the filing's label,
    # no finding of admissibility, and no projection through reversal or remand.
    if x.basis:
        if len(x.basis) != 2 or x.basis[1] != "기각" or x.basis[0] not in REJECT:
            return BLOCK
        more = provisions(idx, REJECT[x.basis[0]])
        if not more:
            return BLOCK
        laws += more
    for h in hits:
        d = idx.book.tl.docs.get(h.key)
        if not d or d["ref"] != "93도836":
            continue
        refs = holding(
            idx,
            h,
            x,
            DISMISSAL,
            0,
            {
                1: (
                    "항소이유서",
                    "직권조사사유",
                    "사실심리의가능성이있는최후의시점은항소기각결정시",
                    "인정판단은정당한것으로수긍",
                    "법리를오해한위법이있다고볼수없",
                )
            },
            "항소이유서미제출로항소기각결정된경우",
            "사실심리의가능성이있는최후시점은항소기각결정시",
        )
        if not refs:
            return BLOCK
        u, *rest = refs
        return (
            "last_merits",
            x.value == "항소기각결정시",
            (
                dict(
                    u,
                    authorized="즉시항고",
                    scope="time_only",
                    attempt=x.basis[0] if x.basis else None,
                ),
                *rest,
                *laws,
            ),
        )
    return NO
