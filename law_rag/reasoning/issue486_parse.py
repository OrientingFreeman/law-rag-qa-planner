"""481. Keep distinct evidentiary objects and the precise effect being asserted."""

import re
from .match366_frame import surface
from .split468_roles import Leaf, formula
from .proof462_burden import burden

GENERAL = {"authorship", "document", "rule"}
MAJORITY = "공소장일본주의의위배여부를판단하는기준및그법적효과"
LATE = "공소장일본주의에위배된공소제기의소송법적효과"
DOC = "서증의증거능력을부여하기위한입증책임"
CHARGE = "형사재판에서공소사실에대한입증책임의소재"
OBJECTS = {
    "formula_inputs": ("charged_element", "scientific_inputs"),
    "authorship": ("admissibility", "검사", "defendant_handwriting"),
    "forfeiture": ("penalty_scope", "confiscation", "substitute_value"),
    "trust": ("admissibility", "검사", "special_reliability"),
}
VIOLATION = r"공소장일본주의에(위배된다|위반된다|위배되지않는다|위반되지않는다)"
DEFENSE = r"공소장일본주의에위배된공소제기(?:라도|의경우),?(?:공소장기재의방식에관하여)?피고인측에서아무런이의제기가없고,?법원(?:도|역시)(범죄사실의실체를파악하는데지장이없다고판단하여)?그대로공판절차를진행한결과증거조사절차가마무리되어법관의심증형성이이루어진단계(?:라면|에서는),?공소장일본주의위배를주장하여(?:이미진행된)?소송절차의효력을다툴수(?:는)?(있다|없다)"


def read(raw):
    s = surface(raw)
    f = burden(s)
    if f and (subject := f.effects[0].subject) in OBJECTS:
        return formula(
            subject,
            *(
                Leaf(x.action, subject, x.value, x.query, OBJECTS[subject])
                for x in f.effects
            ),
        )
    if m := re.fullmatch(
        r"검사가서증을증거로제출한경우,?그서증의증거능력(?:을부여하기위한|에대한)(?:거증|입증|증명)책임은(검사|피고인)에게있다",
        s,
    ):
        return formula(
            "document", Leaf("bearer", "document", m[1], DOC, ("admissibility", "검사"))
        )
    if m := re.fullmatch(DEFENSE, s):
        return formula(
            "objection",
            Leaf(
                "challenge",
                "objection",
                m[2],
                LATE,
                (
                    "no_objection",
                    "express" if m[1] else "continued",
                    "closed",
                    "judicial_impression",
                ),
            ),
        )
    if m := re.fullmatch(
        r"피고인의직접적(?:인)?범죄동기가아닌동기를공소장에기재하는것(?:은|만으로는)"
        + VIOLATION,
        s,
    ):
        return formula(
            "motive",
            Leaf(
                "violation",
                "motive",
                "yes" if "않" not in m[1] else "no",
                MAJORITY,
                ("indirect_only",),
            ),
        )
    if m := re.fullmatch(
        r"피고인의특정을위한경우(?:라도|에도)상습범이나누범요건과무관하게피고인의전과등범죄전력을공소장에기재하는것은"
        + VIOLATION,
        s,
    ):
        return formula(
            "identification",
            Leaf(
                "violation",
                "identification",
                "yes" if "않" not in m[1] else "no",
                MAJORITY,
                (
                    "identification",
                    "including_history",
                ),
            ),
        )
    if m := re.fullmatch(
        r"공소장에는제1항에규정한서류외에사건에관하여법원에예단이생기게할수있는서류기타물건을첨부하거나그내용을인용(하여서는아니된다|할수있다)",
        s,
    ):
        return formula(
            "rule",
            Leaf(
                "attachment",
                "rule",
                m[1],
                "예단이생기게할수있는서류기타물건",
                ("except_paragraph_1",),
            ),
        )
