"""Reviewed projections from complete Supreme Court holdings.

A slot has a literal anchor in the holding and an optional grammar for its
realization in a claim. Only the effect can reverse the result. Never negate
a conclusion merely because an antecedent, party or exception changed.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Slot:
    name: str
    anchor: str
    pattern: str = ""


@dataclass(frozen=True)
class Effect:
    anchor: str
    agrees: str
    contradicts: str


@dataclass(frozen=True)
class Rule:
    name: str
    sources: tuple[str, ...]
    slots: tuple[Slot, ...]
    effect: Effect
    majority: bool = False
    source_order: tuple[str, ...] = ()
    from_title: bool = False


# Shared predicates and connectives. The distinction between absence of a
# requirement and prohibition is intentional.
WHEN = r"(?:경우(?:에는|에|는|라면)?|때(?:에는|에|는)?|다면)"

NEG = r"(?:않는다|아니한다)"
USE = Effect(
    "유죄의증거로삼을수없다",
    r"유죄의증거로(?:사용할|삼을|쓸)수없다",
    r"유죄의증거로(?:사용할|삼을|쓸)수있다",
)
EXCLUDE = Effect(
    "증거능력이부인되어야한다",
    r"(?:유죄의증거로(?:사용할|삼을|쓸)수없다|증거능력이(?:없다|부인되어야한다|인정되지"
    + NEG
    + "))",
    r"(?:유죄의증거로(?:사용할|삼을|쓸)수있다|증거능력이(?:있다|인정된다))",
)
APPLIES = Effect(
    "해당하지아니한다", r"해당하지" + NEG + r"|해당하지아니하는것이다", r"해당한다|해당하는것이다"
)
RECOVERY = Effect(
    "취득한다고볼수도없다",
    r"(?:취득|회복)(?:하지못한다|할수없다|한다고볼수도?없다|하지" + NEG + ")",
    r"(?:취득|회복)(?:한다|할수있다|하게된다)",
)
PRESERVE = (
    Slot(
        "procedure",
        "증거보전절차",
        r"(?:제1회공판기일전(?:에)?)?(?:형사소송법제184조에(?:의한|따른))?증거보전절차(?:에서|로서)",
    ),
    Slot("action", "증인신문을하면서", r"증인신문을(?:하면서|할때|하는경우)"),
    Slot("notice", "증인신문의일시와장소", r"(?:그|위)?증인신문의일시와장소를"),
    Slot("recipients", "피의자및변호인에게", r"피의자(?:및|와)변호인에게"),
    Slot("omission", "미리통지하지아니하여", r"미리통지하지(?:아니하여|않아|않아서)"),
    Slot(
        "opportunity",
        "증인신문에참여할수있는기회를주지아니하였고",
        r"증인신문에참여할(?:수있는)?기회를주지(?:아니하였고|않았고)(?:또|또한)?",
    ),
    Slot("objector", "변호인이제1심공판기일에", r"변호인이제?1심공판기일에"),
    Slot(
        "objection",
        "증인신문조서의증거조사에관하여이의신청을하였다면",
        r"(?:그|위)?증인신문조서의증거조사에(?:관하여|대하여|대해)이의신청을?(?:하였다면|했다면|한"
        + WHEN
        + ")",
    ),
    Slot("object", "증인신문조서는", r"(?:그|위)?증인신문조서는"),
)
NOTICE = (
    Slot("actor", "수사기관이", r"수사기관[이은]|검사[가는]|사법경찰관[이은]"),
    Slot("action", "피의자를신문함에있어서", r"피의자를신문(?:함에있어서|하면서|할때|하는경우)"),
    Slot("recipient", "피의자에게미리", r"(?:그)?피의자에게(?:미리|사전에)"),
    Slot(
        "omission",
        "진술거부권을고지하지않은",
        r"진술거부권을고지하지(?:않았더라도|아니하였더라도|않은" + WHEN + "|아니한" + WHEN + ")",
    ),
    Slot(
        "voluntariness",
        "진술의임의성이인정되는경우라도",
        r"(?:그)?진술의임의성이인정(?:되면|되더라도|되는경우(?:라도|에도|에는)?|된다하더라도)",
    ),
    Slot("object", "그피의자의진술은", r"(?:그)?피의자의진술(?:은|을)"),
)

RULES = (
    Rule(
        "unwarned_statement",
        ("p122291.1", "p138989.1"),
        NOTICE,
        EXCLUDE,
        source_order=("actor", "action", "recipient", "omission", "object", "voluntariness"),
    ),
    Rule(
        "post_indictment_search",
        ("p149734.1",),
        (
            Slot("actor", "검사가", r"검사(?:가|는)"),
            Slot(
                "time",
                "공소제기후",
                r"(?:공소제기|기소)(?:후|이후)(?:에)?(?:형사소송법제215조에따라)?",
            ),
            Slot(
                "issuer",
                "수소법원이외의지방법원판사에게",
                r"수소법원(?:이외의|이아닌|외의)(?:관할)?지방법원판사에게",
            ),
            Slot(
                "warrant",
                "청구하여발부받은영장",
                r"청구(?:하여|해)발부받은영장에(?:의하여|의해|따라)",
            ),
            Slot(
                "action", "압수·수색을하였다면", r"압수·?수색을(?:하였다면|했다면|한" + WHEN + ")"
            ),
            Slot(
                "object",
                "수집된증거는",
                r"(?:그와같이|그에따라|이에따라|그렇게)수집된증거(?:는|를)",
            ),
            Slot("qualification", "원칙적으로"),
        ),
        USE,
    ),
    Rule(
        "lawful_refusal",
        ("p163896.1",),
        (
            Slot("actor", "법정에출석한증인이", r"법정에출석한증인(?:이|은)"),
            Slot(
                "lawfulness",
                "정당하게",
                r"(?:형사소송법(?:제148조제149조등)?에서정한바에따라)?정당하게",
            ),
            Slot("exercise", "증언거부권을행사하여", r"증언거부권을행사(?:하여|해)"),
            Slot("refusal", "증언을거부한경우", r"증언을거부한" + WHEN),
            Slot(
                "provision", "형사소송법제314조의", r"형사소송법제314조(?:의|에서정한|에서규정한)"
            ),
            Slot(
                "category",
                "그밖에이에준하는사유로인하여진술할수없는때",
                r"‘?그밖에이에준하는사유로인(?:하여|해)진술할수없는때’?에",
            ),
        ),
        APPLIES,
        majority=True,
    ),
    Rule(
        "preservation_objection",
        ("p121689.2",),
        PRESERVE,
        Effect("증거능력이없다", r"증거능력이없다", r"증거능력이있다"),
    ),
    Rule(
        "later_authentication",
        ("p121689.2",),
        PRESERVE
        + (
            Slot(
                "initial_effect", "증거능력이없다", r"증거능력이(?:없으나|없지만|없고|없다할것이고)"
            ),
            Slot("witness", "그증인이후에법정에서", r"(?:그|위)증인이(?:후에|나중에|이후)법정에서"),
            Slot(
                "authentication",
                "그조서의진정성립을인정",
                r"(?:그|위)조서의진정성립을인정(?:한다면|하더라도|한다하여|한경우에도)",
            ),
            Slot("object_again", "다시그증거능력을", r"다시(?:그)?증거능력을"),
        ),
        RECOVERY,
    ),
    Rule(
        "misidentified_accused",
        ("p116110.1",),
        (
            Slot("actor", "피의자가"),
            Slot(
                "conduct",
                "다른사람의성명을모용한",
                r"(?:다른사람|타인)의성명을모용(?:한탓으로|하여|해)",
            ),
            Slot(
                "designation",
                "공소장에피모용자가피고인으로표시되었다",
                r"공소장에피모용자가피고인으로표시(?:되었더라도|되었다하더라도|되었어도)(?:이는당사자의표시상의착오일뿐이고)?",
            ),
            Slot(
                "prosecutor",
                "검사는모용자에대하여공소를제기한것이므로",
                r"검사는모용자(?:에대하여|에대해)공소를제기한것이므로",
            ),
            Slot("defendant", "모용자가피고인이되고"),
            Slot("scope", "피모용자에게공소의효력이"),
        ),
        Effect(
            "미친다고는할수없다", r"미친다고는?할수없다|미치지" + NEG, r"미친다|미친다고할수있다"
        ),
    ),
    Rule(
        "record_exclusivity",
        ("p114173.1",),
        (
            Slot(
                "exception",
                "공판조서의기재가명백한오기인경우를제외하고는",
                r"공판조서의기재가명백한오기인경우를제외하고(?:는)?",
            ),
            Slot("proceeding", "공판기일의소송절차로서"),
            Slot("entry", "공판조서에기재된것은", r"공판조서에기재된(?:것은|사항은)"),
            Slot(
                "exclusive",
                "조서만으로써증명하여야하고",
                r"조서만으로써?(?:증명하여야하고|증명해야하고|증명이되지만|증명되지만)",
            ),
            Slot(
                "rebuttal",
                "그증명력은공판조서이외의자료에의한반증이허용되지않는",
                r"그증명력은공판조서(?:이외의|외의)자료에의한반증이허용되지(?:않는|아니하는)",
            ),
        ),
        Effect(
            "절대적인것이다", r"절대적인것이다|절대적이다", r"절대적인것은아니다|절대적이지" + NEG
        ),
    ),
    Rule(
        "territorial_presence",
        ("p159905.1",),
        (
            Slot("jurisdiction", "토지관할", r"토지관할(?:의기준중하나인|에서|에있어|에관한)"),
            Slot("definition", "현재지", r"‘?현재지’?(?:는|란)"),
            Slot("time", "공소제기당시", r"(?:공소제기|기소)당시"),
            Slot(
                "actor",
                "피고인이현재한장소로서",
                r"피고인이(?:현재한|있던)장소로(?:서)?(?:임의에의한현재지뿐만아니라)?",
            ),
            Slot("condition", "적법한강제에의한현재지도", r"적법한강제에(?:의한|따른)현재지도"),
        ),
        Effect(
            "이에해당한다",
            r"(?:이에)?(?:해당|포함)된다|이에해당한다",
            r"(?:이에)?(?:해당하지|포함되지)" + NEG,
        ),
    ),
)

RULES += (
    Rule(
        "stop_suspicion",
        ("p172751.1",),
        (
            Slot(
                "procedure",
                "불심검문",
                r"(?:경찰관의)?불심검문(?:이적법하려면|의적법요건으로는?|을위해서는?)",
            ),
            Slot("target", "불심검문대상자에게", r"(?:반드시)?불심검문대상자에게"),
            Slot(
                "threshold",
                "형사소송법상체포나구속에이를정도의혐의가있을것을",
                r"형사소송법상체포(?:나|또는)구속에이를정도의혐의가있을것을",
            ),
        ),
        Effect("요한다고할수는없다", r"요한다고할수는?없다|요하지" + NEG, r"요한다|필요로한다"),
    ),
    Rule(
        "officer_identity",
        ("p176476.1",),
        (
            Slot("actor", "검문하는사람이경찰관이고"),
            Slot("purpose", "검문하는이유가범죄행위에관한것임을"),
            Slot(
                "awareness",
                "피고인이충분히알고있었다고보이는경우",
                r"(?:피고인|불심검문대상자|검문대상자)(?:이|가)충분히알고있었다고보이는경우(?:라도|에는|에도)",
            ),
            Slot(
                "omission",
                "신분증을제시하지않았다고하여",
                r"(?:경찰관이(?:그에게)?)?신분증을제시하지(?:않았다면|않았다고하여|않았더라도)",
            ),
            Slot("subject", "그불심검문이", r"그불심검문[은이]"),
        ),
        Effect(
            "위법한공무집행이라고할수없다",
            r"위법한공무집행이라고할수는?없다",
            r"위법한공무집행이다",
        ),
    ),
    Rule(
        "accompaniment_limit",
        ("p115647.1",),
        (
            Slot("actor", "경찰관", r"경찰관[은이](?:불심검문하여)?(?:경찰관직무집행법에따라)?"),
            Slot("condition", "임의동행한경우", r"경찰관서로임의동행한(?:사람|자)을"),
            Slot("duration", "6시간을초과하여", r"(?:6|여섯)시간을?(?:초과하여|넘겨)"),
            Slot("place", "경찰관서에"),
        ),
        Effect("머물게할수없다", r"머물게할수없다", r"머물게할수있다"),
    ),
)

# Full sentences whose intermediate wording is extracted from the source.
# New projections specify cut points, not a copy of the premise.
SENTENCES = (
    (
        "cross_examination",
        "p215545.1",
        (
            ("procedure", "형사소송법제297조"),
            ("actor", "재판장은"),
            ("condition", "증인이피고인의면전에서"),
            ("measure", "피고인을퇴정하게하고"),
            ("limitation", "피고인의직접적인증인대면을"),
            ("exception", "이러한경우에도"),
            ("right", "피고인의반대신문권을"),
        ),
        Effect("허용될수없다", r"허용될수없다|허용되지" + NEG, r"허용된다|허용될수있다"),
    ),
    (
        "minimum_force",
        "p199857.2",
        (
            ("procedure", "압수·수색의방법으로소변을채취하는경우"),
            ("efforts", "압수대상물인"),
            ("resistance", "피의자가인근병원"),
            ("condition", "임의동행을기대할수없는"),
            ("actor", "수사기관으로서는"),
            ("purpose", "소변채취에적합한장소로"),
            ("limit", "필요최소한의유형력"),
        ),
        Effect("허용된다", r"허용된다|허용될수있다", r"허용되지" + NEG + r"|허용될수없다"),
    ),
)

# Only these two propositions share the disputed statement. The second
# proposition in the joint reading depends on the first for its antecedent.
INQUIRY = Rule(
    "voluntariness_inquiry",
    ("p84842.2",),
    (
        Slot(
            "record",
            "기록상진술증거의임의성에관하여",
            r"기록상진술증거의임의성에(?:관하여|대하여|관해)",
        ),
        Slot(
            "condition",
            "의심할만한사정이나타나있는경우에는",
            r"의심할만한사정이나타나있는경우(?:에는|에)?",
        ),
        Slot("actor", "법원은", r"법원[은이]"),
        Slot("initiative", "직권으로"),
        Slot(
            "object", "그임의성여부에관하여조사를", r"그임의성여부에(?:관하여|대하여|관해)조사를?"
        ),
    ),
    Effect("하여야하고", r"하여야한다|해야한다", r"할의무가없다|할필요가없다"),
)
BURDEN = Rule(
    "voluntariness_burden",
    ("p84842.1",),
    (
        Slot("actor", "검사가"),
        Slot("proof", "그임의성의의문점을없애는증명을"),
        Slot("failure", "하지못한경우에는", r"하지못한경우(?:에는|에)?"),
        Slot("object", "그진술증거는", r"그진술증거[는의]"),
    ),
    Effect(
        "증거능력이부정된다", r"증거능력이(?:부정된다|인정되지" + NEG + ")", r"증거능력이인정된다"
    ),
)
RULES += (INQUIRY, BURDEN)
