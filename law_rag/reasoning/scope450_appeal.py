"""445. Test a general permission using one included class of orders.

A ruling excluding evidence during trial is procedural. It concerns neither
custody nor seizure. Its timing under Rule 138 is not an appeal provision.
Never infer a universal prohibition from this one counterexample.
"""

from .effect438_forms import surface
from .effect438_remedy import lookup, TEXT
from .match366_frame import digest
from .route372_rank import provisions
from .route372_scope import statute

REQUIRED = {
    "cpa.296.1": TEXT["cpa.296.1"],
    "cpa.296.2": "법원은전항의신청에대하여결정을하여야한다",
    "rules.138.0": "이의신청에대한법제296조제2항또는법제304조제2항의결정은이의신청이있은후즉시이를하여야한다",
    "rules.139.4": "증거조사를마친증거가증거능력이없음을이유로한이의신청을이유있다고인정할경우에는그증거의전부또는일부를배제한다는취지의결정을하여야한다",
    "cpa.402.0": "법원의결정에대하여불복이있으면항고를할수있다.단,이법률에특별한규정이있는경우에는예외로한다",
    "cpa.403.1": "법원의관할또는판결전의소송절차에관한결정에대하여는특히즉시항고를할수있는경우외에는항고를하지못한다",
    "cpa.403.2": "전항의규정은구금,보석,압수나압수물의환부에관한결정또는감정하기위한피고인의유치에관한결정에적용하지아니한다",
}
# Reviewed complete articles containing an immediate appeal reference,
# including the antecedents of "전항" and "제1항". A new edition changing
# any such article needs a fresh review of the statutory exceptions.
REVIEWED = "0a71e389d9bb07dac351089b3bb4716e226fa7be4513cac0f69a52114ba01b70"


def inventory(idx):
    rows = {
        k: surface(r["text"])
        for k, r in provisions(idx)
        if k.startswith(("cpa.", "rules.", "jury."))
    }
    articles = {k.rsplit(".", 1)[0] for k, t in rows.items() if "즉시항고" in t}
    return digest({k: t for k, t in rows.items() if k.rsplit(".", 1)[0] in articles})


def exact(idx, required, action):
    units = []
    for k, t in required.items():
        pair = statute(idx, k)
        if not pair or surface(pair[0]["text"]) != t:
            return ()
        row, unit = pair
        if digest(row["text"]) != unit["hash"] or unit["day"] > idx.book.day:
            raise ValueError("changed provision")
        units.append(dict(unit, action=action))
    return tuple(units)


def check(idx, x):
    if x.action != "appeal":
        return lookup(idx, x)
    if x.guard != "판단된사항" or not x.positive:
        return "appeal_scope", None, ()
    units = exact(idx, REQUIRED, x.action)
    if not units or inventory(idx) != REVIEWED:
        return "unreviewed_exceptions", None, ()
    return (
        "counterexample",
        False,
        tuple(
            dict(u, limit="prejudgment_evidence_exclusion", exceptions=REVIEWED)
            for u in units
        ),
    )
