"""469. Keep proof objects, quantified permissions and conditional effects distinct."""

import re
from .match366_frame import surface
from .scope450_agency import read as agency
from .split468_roles import Leaf, formula
from .split468_parse import read as previous

GENERAL = {"charge", "delegation"}
BURDEN = r"(?:거증|입증|증명)책임은(검사|피고인)에게있다"
CHARGE = re.compile(
    r"(?:형사재판에서|형사재판에있어서)?(?:공소사실|공소가제기된범죄사실|공소된범죄사실)에(?:대한|관한)"
    + BURDEN
)
ABSENCE = re.compile(
    r"피고인이(?:범행현장부재(?:\(alibi\)|\(알리바이\))?|알리바이)를주장(?:한|하는)경우(?:에는)?,?이에(?:대한|관한)"
    + BURDEN
)
QUERY = "형사재판에서공소사실에대한입증책임의소재"


def read(raw):
    s = surface(raw)
    if m := CHARGE.fullmatch(s):
        return formula("charge", Leaf("bearer", "charge", m[1], QUERY))
    if m := ABSENCE.fullmatch(s):
        return formula(
            "absence",
            Leaf(
                "bearer",
                "absence",
                m[1],
                QUERY,
                ("charged_presence", "objective_burden", "majority"),
            ),
        )
    if f := agency(s):
        (x,) = f.effects
        if f.kind == "silence":
            if x.positive:
                return formula(
                    "blanket",
                    Leaf(
                        "permission",
                        "unqualified",
                        "yes",
                        "고발의대리는허용되는지여부",
                        ("no_express_grant",),
                    ),
                )
            return
        if x.guard in ("고소", "고소취소", "고발"):
            kind = "report" if x.guard == "고발" else "delegation"
            return formula(
                kind,
                Leaf(
                    "permission",
                    x.guard,
                    "yes" if x.positive else "no",
                    x.guard + "의대리는허용되는지여부",
                ),
            )
    f = previous(raw)
    if f and f.kind == "lending":
        return f
