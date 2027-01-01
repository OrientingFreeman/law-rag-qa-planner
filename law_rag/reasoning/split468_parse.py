"""465. Resolve the operator only after each independent claim is proved."""

import re
from .split468_roles import Leaf, formula, situation
from .dep384_logic import Formula
from .split468_scope import inspect
from .review444_roles import notice

GENERAL = {"joint_notice", "review_grounds", "inseparable"}
PREFIX = r"(?:피고사건의)?(?:판결|재판)(?:중|가운데)"
PART = r"(?:몰수또는추징|몰수|추징)에관한부분"
SCOPE = r"(?:그)?상소의효력은그부분과불가분의관계에있는본안에관한판단부분에까지"
REACH = "일부에대한상소는그일부와불가분의관계에있는부분에대하여도효력이미친다"
TRANSFER = "불가분의관계에있는재판의일부만을상소한경우의효력"


def general(s):
    if f := notice(s):
        return formula(
            "joint_notice",
            *(Leaf(x.action, "notice", "yes", x.query, (x.guard,)) for x in f.effects),
        )
    if m := re.fullmatch(
        r"공판의공개에관한규정에위반한때에는,?(항소|상고)이유(?:(또는|및)(항소|상고)이유)?가된다",
        s,
    ):
        if m[1] == m[3]:
            return
        leaves = tuple(
            Leaf("grounds", stage, "yes", "공판의공개에관한규정에위반한때")
            for stage in (m[1], m[3])
            if stage
        )
        return Formula("or" if m[2] == "또는" else "and", leaves, "review_grounds")
    if m := re.fullmatch(
        PREFIX
        + "("
        + PART
        + r")만을불복대상으로삼아상소가제기된경우(?:에는)?,?"
        + SCOPE
        + r"미쳐,?그전부가상소심(?:으로|에)이심(된다|되지않는다|되지아니한다)",
        s,
    ):
        # The relation is explicit. Never assume that any particular
        # confiscation order must be inseparable from the remainder.
        return formula(
            "inseparable",
            Leaf("reach", "inseparable", "yes", REACH, (m[1],)),
            Leaf(
                "transfer",
                "inseparable",
                "yes" if m[2] == "된다" else "no",
                TRANSFER,
                (m[1],),
            ),
        )
    if m := re.fullmatch(
        r"일부에대한상소는그일부와불가분의관계에있는부분에대하여도효력이(미친다|미치지않는다|미치지아니한다)",
        s,
    ):
        return formula(
            "inseparable",
            Leaf("reach", "inseparable", "yes" if m[1] == "미친다" else "no", REACH),
        )


def read(raw):
    sc = inspect(raw)
    if sc.stop:
        return
    s = sc.text
    if f := general(s) or situation(sc):
        return f
    if m := re.fullmatch(
        r"약식명령에대한정식재판청구가제기된경우(?:에는)?,?법원이증거서류(?:및|와)증거물을검사에게반환하지(?:않고|아니하고)보관하고있더라도,?그이전에이미적법하게제기된공소제기(?:의)?절차가(위법한것은아니다|위법하지않다|위법하다)",
        s,
    ):
        return formula(
            "custody",
            Leaf(
                "prior_validity",
                "retention",
                "invalid" if m[1] == "위법하다" else "preserved",
                "정식재판청구후법원이위증거서류와증거물을검사에게반환하지않은것이위법한지여부",
            ),
        )
    if m := re.fullmatch(
        r"폐지된형벌(?:관련|에관한)법령이당초부터위헌·무효인경우(?:에는)?,?그법령을적용하여공소(?:가)?제기된피고사건에대하여법원은(면소|무죄)(?:의)?판결을(?:하여야|해야)한다",
        s,
    ):
        return formula(
            "disposition",
            Leaf(
                "remedy",
                "void_from_start",
                m[1],
                "폐지된형벌관련법령이당초부터위헌·무효인경우그법령을적용하여공소가제기된피고사건",
            ),
        )
    if m := re.fullmatch(
        r"항소이유서미제출을이유로항소법원이항소기각결정을하여피고인이(상고|즉시항고)하였으나대법원이\1를기각한경우,?기판력의기준시점은(항소기각결정시|대법원기각시)이다",
        s,
    ):
        return formula(
            "cutoff",
            Leaf(
                "last_fact_finding",
                "appeal_dismissal",
                m[2],
                "항소이유서미제출로항소기각결정된경우제1심판결의확정력이미치는시간적한계",
                (m[1],),
            ),
        )
    if m := re.fullmatch(
        r"공개주의는검사의공소제기절차에는적용되지않으므로공소제기전까지피고인이공소제기의여부나그내용을알수없었다고하더라도공개주의에위반되지않는다",
        s,
    ):
        q = "헌법제109조가공소제기절차에적용되는지여부"
        return formula(
            "publicity",
            Leaf("applies", "filing", "no", q),
            Leaf("violation", "filing", "no", q),
        )
