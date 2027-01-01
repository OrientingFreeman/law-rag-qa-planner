"""458. Parse each asserted proof standard and bearer independently."""

import re
from .proof462_forms import Claim, formula, surface

PUBLIC = (
    r"(?:「형법」|형법)제310조(?:의“형법제307조제1항의행위가진실한사실로서오로지공공의이익에관한때에는(?:벌|처벌)하지아니한다\.”는규정과관련하여|에따라)"
    r"(?:피고인이|행위자가)주장하는사실이진실(?:한사실)?로서오로지공공의이익에(?:해당하는지여부|관한것이라는점)"
)
WIDMARK = r"주취정도를계산하기위(?:해|하여)위드마크공식을(?:적용|사용)하는경우(?:에는)?,?그전제사실(?:이되는섭취한알코올의양,음주시각,체중등의사실)?"
DOCUMENT = r"검사가피고인의자필진술서를유죄의증거로제출하는경우(?:에는)?,?그진술서의"
MATTERS = {
    "public_interest": (PUBLIC, "명예훼손죄의위법성조각사유에대한거증책임"),
    "formula_inputs": (
        WIDMARK,
        "위드마크공식을사용하여주취정도를계산함에있어그전제사실을인정하기위한입증정도",
    ),
    "authorship": (
        DOCUMENT + r"(?:진정성립|성립의진정)",
        "피고인의자필진술서의증거능력의요건과그입증정도",
    ),
    "trust": (
        DOCUMENT + r"(?:특신상태|특히신빙할수있는상태)",
        "피고인의자필진술서의증거능력의요건과그입증정도",
    ),
    "forfeiture": (
        r"(?:몰수의대상이되는지여부또는추징액의인정등)?몰수·추징(?:의)?사유",
        "몰수추징의대상여부나추징액의인정",
    ),
    "charge": (
        r"(?:형사재판에있어서)?공소사실",
        "형사재판에있어서공소사실에대한거증책임",
    ),
}
STANDARD = r"(자유로운|엄격한)증명의대상"
HOLDER = r"(?:거증|입증|증명)책임[은이](검사|피고인|행위자)에게있다"
PAIR = re.compile(
    r"(.+?)(?:에관한|에대한|의)(?:입증|증명)은"
    + STANDARD
    + r"(?:이면서도|이며|이고),?"
    + HOLDER
)
LEVEL = re.compile(r"(.+?)(?:에관한|에대한|의)(?:입증|증명)은" + STANDARD + "이다")
PARTY = re.compile(r"(.+?)(?:에관한|에대한|의)" + HOLDER)


def burden(raw):
    s = surface(raw)
    if m := PAIR.fullmatch(s):
        standard, party = m[2], m[3]
    elif m := LEVEL.fullmatch(s):
        standard, party = m[2], None
    elif m := PARTY.fullmatch(s):
        standard, party = None, m[2]
    else:
        return
    for subject, (pattern, query) in MATTERS.items():
        if not re.fullmatch(pattern, m[1]):
            continue
        leaves = []
        if standard:
            leaves.append(Claim("standard", subject, standard, query))
        if party:
            if party == "행위자" and subject != "public_interest":
                return
            leaves.append(Claim("bearer", subject, party, query))
        return formula("burden", *leaves)
