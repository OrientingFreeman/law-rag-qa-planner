"""475. Parse effects without supplying the legally correct date or procedure."""

import re
from .match366_frame import surface
from .split468_roles import Leaf, formula

ORDER = "포괄일죄의관계에있는범행일부에대하여약식명령이확정된경우면소판결의대상"
CUTOFF = "항소이유서미제출로항소기각결정된경우제1심판결의확정력이미치는시간적한계"
SCOPE = "경합범중일부에대하여무죄일부에대하여유죄를선고한제1심판결에대하여검사만이무죄부분에대해항소한경우항소심에서이를파기할때의파기범위"
COMP = "유죄판결에대하여상소를제기하지아니하고배상명령에대하여만"
GENERAL = {"compensation", "subsequent", "transfer", "procedure", "partial_statute"}
UNIT = r"포괄(?:일|1)죄의관계에있는범행(?:의)?일부에(?:관하여|대하여)약식명령이확정(?:되었다면|된경우(?:에는)?),?"
EVENT = r"(발령시|고지시|확정시)"
DISMISS = r"항소이유서미제출을이유로항소법원이항소기각결정을(?:하여피고인이(상고|즉시항고)하였으나대법원이\1를기각한|한)경우(?:에는)?,?"
APPEAL = r"(수개의(?:「마약류관리에관한법률」|마약류관리에관한법률)위반으로기소된사안에서선고된|경합범으로동시에기소된사건에서선고된)일부유죄,?일부무죄의제1심(?:법원)?판결에대하여검사만(?:이)?무죄부분에(?:대해서|대하여)항소한경우,?항소심에서이를파기할때에는"
COMP_GUARD = r"(?:유죄판결과동시에배상명령이선고된경우,?)?피고인(?:이|은)유죄판결에(?:대해서|대하여)상소를제기하지(?:않고|아니하고)배상명령에(?:대해서만|대하여만)"
ALLOW = r"(허용된다|허용되지않는다|허용되지아니한다)"


def read(raw):
    s = surface(raw)
    if m := re.fullmatch(
        UNIT
        + r"그약식명령의"
        + EVENT
        + r"를기준으로하여그(?:이)?전의범행에대하여는(면소|무죄|공소기각)(?:의)?판결을하고,?그이후의범행에(?:대해서만|대하여서만)(1개|일개|수개)의범죄로처벌(?:하여야|해야)한다",
        s,
    ):
        return formula(
            "order",
            Leaf("boundary", "order", m[1], ORDER),
            Leaf("before", "order", m[2], ORDER, (m[1],)),
            Leaf(
                "after",
                "order",
                "multiple" if m[3] == "수개" else "single",
                ORDER,
                (m[1],),
            ),
        )
    if m := re.fullmatch(
        UNIT + r"(?:그)?약식명령의기판력의기준시점은" + EVENT + "이다", s
    ):
        return formula("order", Leaf("boundary", "order", m[1], ORDER))
    if m := re.fullmatch(
        DISMISS
        + r"기판력의기준시점은(항소기각결정시|제1심판결선고시|대법원기각시|항소기각결정확정시)이다",
        s,
    ):
        basis = (m[1], "기각") if m[1] else ()
        return formula("cutoff", Leaf("boundary", "dismissal", m[2], CUTOFF, basis))
    if m := re.fullmatch(
        APPEAL
        + r"유죄로확정된부분까지(?:다시)?심리하여위무죄부분과함께형을선고(?:하여야|해야)한다",
        s,
    ):
        basis = (m[1], "검사만", "무죄부분", "유죄부분확정")
        return formula(
            "partial",
            Leaf("review", "severed", "include", SCOPE, basis),
            Leaf("sentence", "severed", "joint", SCOPE, basis),
        )
    if m := re.fullmatch(
        APPEAL + r"(무죄부분만|유죄부분까지)파기(?:하여야|해야)한다", s
    ):
        if not m[1].startswith("경합범"):
            return
        return formula(
            "partial",
            Leaf("reverse", "severed", m[2], SCOPE, (m[1], "검사만", "무죄부분")),
        )
    if m := re.fullmatch(
        COMP_GUARD + r"(?:독립적으로)?(상소|즉시항고)를제기하는것은" + ALLOW, s
    ):
        return formula(
            "compensation",
            Leaf(
                "independent",
                "award",
                "yes" if m[2] == "허용된다" else "no",
                COMP,
                (m[1],),
            ),
        )
    if m := re.fullmatch(
        COMP_GUARD
        + r"상소제기기간에(?:「형사소송법」에따른)?즉시항고를할수(있다|없다)",
        s,
    ):
        return formula(
            "compensation",
            Leaf(
                "independent",
                "award",
                "yes" if m[1] == "있다" else "no",
                COMP,
                ("즉시항고",),
            ),
        )
    if m := re.fullmatch(
        r"배상명령에대한즉시항고제기후상소권자의적법한상소가있는경우,?즉시항고는(취하된것으로본다|효력을유지한다)",
        s,
    ):
        return formula("subsequent", Leaf("later", "award", m[1], COMP))
    if m := re.fullmatch(
        r"유죄판결에대한상소가제기된경우(?:에는)?,?배상명령은피고사건과함께상소심으로(이심된다|이심되지않는다)",
        s,
    ):
        return formula(
            "transfer",
            Leaf("transfer", "award", m[1], "배상명령은피고사건과함께상소심으로"),
        )
    if m := re.fullmatch(
        r"항소이유서미제출을이유로한항소기각결정에대하여는(즉시항고|상고)를할수(있다|없다)",
        s,
    ):
        return formula(
            "procedure",
            Leaf(
                "remedy",
                "dismissal",
                "yes" if m[2] == "있다" else "no",
                "항소이유서를제출하지아니한때에는결정으로항소를기각",
                (m[1],),
            ),
        )
    if m := re.fullmatch(r"상소는재판의일부에대하여할수(있다|없다)", s):
        return formula(
            "partial_statute",
            Leaf(
                "permission",
                "part",
                "yes" if m[1] == "있다" else "no",
                "상소는재판의일부에대하여",
            ),
        )
