"""435. Bind the exception to its own object, not to every interlocutory order."""

import re
from .effect438_forms import Effect, formula, surface
from .match366_frame import digest
from .route372_scope import statute

STAY = re.compile(
    r"즉시항고는재판의집행을정지(?:시키|하)는효력이(있|없)(?:지만|으나|고),?"
    r"기피신청에대한(?:간이기각결정|제20조제1항의기각결정)에대하여제기하는즉시항고에는(?:그러한|그|재판의집행을정지하는)효력이(있|없)다"
)
AGAIN = re.compile(
    r"이의신청에대한결정에의하여판단이된사항에(?:대해서는|대하여는)다시이의신청을할수(?:는)?(없|있)(?:으나|지만|고),?항고는(허용된다|허용되지않는다)"
)
WHEN = re.compile(
    r"(증거조사|재판장의처분)에(?:대한|관한)이의신청은개개의행위,처분또는결정시마다즉시(하여야한다|해야한다|할필요가없다)"
)


def read(raw):
    s = surface(raw)
    if m := STAY.fullmatch(s):
        return formula(
            "stay",
            Effect("즉시항고", "general_stay", m[1] == "있", "재판의집행은정지된다"),
            Effect(
                "기피신청간이기각",
                "summary_stay",
                m[2] == "있",
                "제20조제1항의기각결정에대한즉시항고",
            ),
        )
    if m := AGAIN.fullmatch(s):
        return formula(
            "objection",
            Effect("판단된사항", "repeat", m[1] == "있", "다시이의신청을할수없다"),
            Effect(
                "판단된사항",
                "appeal",
                m[2] == "허용된다",
                "판결전의소송절차에관한결정에대하여는항고",
            ),
        )
    if m := WHEN.fullmatch(s):
        return formula(
            "timing",
            Effect(
                m[1],
                "immediate",
                m[2] != "할필요가없다",
                "개개의행위,처분또는결정시마다그이유를간결하게명시하여즉시",
            ),
        )


TEXT = {
    "cpa.410.0": "즉시항고의제기기간내와그제기가있는때에는재판의집행은정지된다",
    "cpa.20.1": "기피신청이소송의지연을목적으로함이명백하거나제19조의규정에위배된때에는신청을받은법원또는법관은결정으로이를기각한다",
    "cpa.23.1": "기피신청을기각한결정에대하여는즉시항고를할수있다",
    "cpa.23.2": "제20조제1항의기각결정에대한즉시항고는재판의집행을정지하는효력이없다",
    "rules.140.0": "이의신청에대한결정에의하여판단이된사항에대하여는다시이의신청을할수없다",
    "rules.136.0": "법제304조제1항의규정에의한이의신청은법령의위반이있음을이유로하여서만이를할수있다",
    "cpa.304.1": "검사,피고인또는변호인은재판장의처분에대하여이의신청을할수있다",
    "cpa.296.1": "검사,피고인또는변호인은증거조사에관하여이의신청을할수있다",
}
WHEN_RULE = re.compile(
    r"제(135조(?:의2)?)및제136조에규정한이의신청\(이하이절에서는“이의신청”이라한다\)은개개의행위,처분또는결정시마다그이유를간결하게명시하여즉시이를하여야한다"
)
OBJECTION = "법제296조제1항의규정에의한이의신청은법령의위반이있거나상당하지아니함을이유로하여이를할수있다.다만,법제295조의규정에의한결정에대한이의신청은법령의위반이있음을이유로하여서만이를할수있다"


def lookup(idx, x):
    if x.action == "appeal":
        # The repeat bar does not classify the decision or resolve statutory exceptions.
        return "appeal_scope", None, ()
    keys = {
        "general_stay": ["cpa.410.0"],
        "summary_stay": ["cpa.20.1", "cpa.23.1", "cpa.23.2"],
        "repeat": ["rules.140.0"],
    }
    required = {k: TEXT[k] for k in keys.get(x.action, ())}
    if x.action == "immediate":
        data = statute(idx, "rules.137.0")
        m = data and WHEN_RULE.fullmatch(surface(data[0]["text"]))
        if not m:
            return "timing_scope", None, ()
        required["rules.137.0"] = m[0]
        if x.guard == "증거조사":
            required["rules.135-2.0" if m[1].endswith("의2") else "rules.135.0"] = (
                OBJECTION
            )
            required["cpa.296.1"] = TEXT["cpa.296.1"]
        else:
            for k in ("rules.136.0", "cpa.304.1"):
                required[k] = TEXT[k]
    if not required:
        return "unmapped", None, ()
    units = []
    for k, expected in required.items():
        data = statute(idx, k)
        if not data:
            return "missing_legislation", None, ()
        row, u = data
        if digest(row["text"]) != u["hash"] or u["day"] > idx.book.day:
            raise ValueError("invalid citation")
        if surface(row["text"]) != expected:
            return (
                "cross_reference" if x.action == "immediate" else "restriction",
                None,
                (),
            )
        units.append(dict(u, action=x.action))
    return (
        "statutory",
        x.positive == (x.action in ("general_stay", "immediate")),
        tuple(units),
    )
