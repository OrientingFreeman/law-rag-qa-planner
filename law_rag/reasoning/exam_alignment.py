"""Role-preserving reformulations and explicit legal consequences for selected topics."""

import re

from .exam_knowledge import NORMS, compare

# Search may treat related words as neighbours, but proof requires one entire
# reading. Conditions can move as a unit. Do not infer converse implications.
FRAMES = {
    "analogy.temporary": (
        "법원은",
        "증거로만압수한물건을소유자나소지자가계속사용해야하면",
        "원형을보존하고신속히가환부@의무",
    ),
    "analogy.withdraw": ("고소권자는", "수사기관또는법원에", "서면또는구술로고소를취소@허용"),
    "analogy.renew": (
        "법원은",
        "공판개시후새로운배심원이나예비배심원이참여하면",
        "공판절차를갱신@의무",
    ),
    "analogy.assign_back": (
        "합의부는",
        "1심공소장변경으로단독판사관할이되면",
        "사건을단독판사에게재배당@의무",
    ),
    "analogy.transfer": (
        "법원은",
        "공소장변경으로단독사건이합의부관할이되면",
        "결정으로사건을이송@의무",
    ),
    "analogy.absence": (
        "항소법원은",
        "피고인이적법한소환에도이유없이한번만불출석한경우",
        "피고인진술없이판결@허용",
    ),
    "analogy.re_arrest": (
        "수사기관은",
        "보증금을내고석방된피의자가주거제한을위반하면",
        "같은범죄로다시체포@허용",
    ),
    "analogy.danger": (
        "수사기관은",
        "적부심으로단순석방된피의자가도망할우려만으로",
        "같은범죄로다시체포@허용",
    ),
    "analogy.expense": (
        "고등법원은",
        "재정신청인이신청을취소하면",
        "결정으로신청인에게절차비용을부담하게@허용",
    ),
    "analogy.revoke": ("검사는", "공소장부본이송달된후에도1심선고전이면", "공소를취소@허용"),
    "analogy.participation": (
        "변호인이되려는자는",
        "피의자를신문할때",
        "변호인과같은참여권이@존재",
    ),
    "relation.general.guardian": (
        "피해자의법정대리인은",
        "피해자본인의고소권이사라져도",
        "독자적으로고소@허용",
    ),
    "relation.general.hearing_date": ("재판장은", "직권으로", "공판기일을변경@허용"),
    "relation.general.own_evidence": ("법원은", "당사자의신청없이", "증거를조사@허용"),
    "relation.general.bail_days": (
        "법원은",
        "특별한사정이없는한",
        "보석청구를받은날부터7일이내에결정@의무",
    ),
    "relation.general.petition_notice": (
        "법원은",
        "재정신청서를받은날부터10일이내에",
        "피의자외에재정신청인에게도그사유를통지@의무",
    ),
    "analogy.protect": (
        "법원은",
        "피해자를신문할때신변보호를위해피해자의신청이있으면",
        "결정으로심리를비공개로할@여부",
    ),
    "analogy.initiation": (
        "법원은",
        "피고인의희망에따라국민참여재판을진행하면",
        "별도의개시결정을@의무",
    ),
    "analogy.illness": (
        "법원은",
        "피고인이아파서출석하지못하고무죄가명백하면",
        "피고인없이재판@허용",
    ),
    "analogy.request": (
        "변호인은",
        "검사가증거서류의열람등사를거부하면",
        "법원에열람등사허용을신청@허용",
    ),
    "analogy.missing_brief": (
        "항소심에서는",
        "쌍방항소중검사의항소가이유서미제출로기각되면",
        "불이익변경금지가@적용",
    ),
    "analogy.reopen": ("검사는", "불기소처분후공소시효가완성되기전이면", "다시기소@허용"),
    "analogy.necessary": (
        "법원은",
        "필요적변호사건에서변호인없이심리하면",
        "소송행위가무효가@성립",
    ),
    "analogy.remand_limit": (
        "환송받은항소심은",
        "피고인만상고하여파기환송된경우",
        "종전항소심보다무거운형을선고@허용",
    ),
}

PHRASES = (
    ("재판날짜를", "공판기일을"),
    ("공판날짜를", "공판기일을"),
    ("재판날짜", "공판기일"),
    ("공판날짜", "공판기일"),
    ("재판기일", "공판기일"),
    ("공판기일을바꿀수", "공판기일을변경할수"),
    ("공판기일을바꾸는것이", "공판기일을변경하는것이"),
    ("직권에의해", "직권으로"),
    ("스스로의직권으로", "직권으로"),
    ("소송당사자의신청이없어도", "당사자의신청없이"),
    ("당사자가신청하지않아도", "당사자의신청없이"),
    ("법정대리인은피해자자신의", "법정대리인은피해자본인의"),
    ("피해자본인의고소권이소멸해도", "피해자본인의고소권이사라져도"),
    ("독립해서고소", "독자적으로고소"),
    ("단독으로고소", "독자적으로고소"),
    ("서면이나구술로", "서면또는구술로"),
    ("글이나말로", "서면또는구술로"),
    ("고소를철회", "고소를취소"),
    ("공소를취하", "공소를취소"),
    ("소추시효", "공소시효"),
    ("기소를취소", "공소를취소"),
    ("공소장사본", "공소장부본"),
    ("제일심", "1심"),
    ("1심판결선고전", "1심선고전"),
    ("일심선고전", "1심선고전"),
    ("1심선고이전", "1심선고전"),
    ("배심재판", "국민참여재판"),
    ("신청을철회하면", "신청을취소하면"),
    ("새배심원", "새로운배심원"),
    ("주거제한을어기면", "주거제한을위반하면"),
    ("재차체포", "다시체포"),
    ("동일한범죄로", "같은범죄로"),
    ("재체포", "다시체포"),
    ("열람및등사", "열람등사"),
    ("피고인의진술없이", "피고인진술없이"),
    ("한차례만", "한번만"),
    ("정당한사유없이", "이유없이"),
    ("재정신청서를송부받은", "재정신청서를받은"),
    ("특별한사정이없다면", "특별한사정이없는한"),
    ("특별한사정이없으면", "특별한사정이없는한"),
    ("다시공소를제기", "다시기소"),
    ("다시공소제기", "다시기소"),
    ("검사가증거서류열람등사를", "검사가증거서류의열람등사를"),
    ("증거서류의열람과등사", "증거서류의열람등사"),
)


def paraphrase(text):
    for src, dst in PHRASES:
        text = text.replace(src, dst)
    return text


def projections():
    for key, (actor, condition, effect) in FRAMES.items():
        if NORMS[key].expected not in {"긍정", "부정"}:
            raise ValueError(key)
        for a, b in ((actor, condition), (condition, actor)):
            for sep in ("", ","):
                yield key, a + sep + b + effect


FORMS = {
    "판결로공소를기각": "공소기각판결",
    "결정으로공소를기각": "공소기각결정",
    "공소기각의결정으로소송을종결": "공소기각결정",
    "공소기각결정을": "공소기각결정",
    "공소기각판결을": "공소기각판결",
    "면소판결을": "면소판결",
    "무죄판결을": "무죄판결",
}
FORM = "(" + "|".join(FORMS) + ")해야한다"
VENUE = (
    r"동일사건이사물관할을달리하는수개의법원에계속(?:\(係屬\))?된(?:경우|때에는)(?:법원)?(합의부|단독판사)(?:가|는)심판하(?:고|며),"
    r"(?:관할의경합으로심판을하지않게된법원은|심판하지않게된법원은|동일사건이법원합의부에계속되고있는것이발견되면단독판사는)"
)
TIME = r"([1-9][0-9]{0,2})"
ORIGIN = r"(체포|압수)(?:한때|시)(?:로)?부터" + TIME + "시간이내에"


def derive(s, year):
    """No open-world defaults. Require a full premise and a supported conclusion."""

    def step(key, value, from_key=None):
        c = compare(key, value, year)
        c["alignment"] = "derived" if from_key else "slot"
        if from_key:
            c["depends_on"] = from_key
        return c

    if m := re.fullmatch(VENUE + FORM, s):
        return [
            step("venue.priority", m[1]),
            step("ruling.competing_courts", FORMS[m[2]], "venue.priority"),
        ]
    if m := re.fullmatch(
        r"(?:기소후판결의확정이없이(?:기소|공소를제기)한때로부터|기소후확정판결없이)"
        + TIME
        + r"년이경과한경우"
        + FORM,
        s,
    ):
        if m[1] != NORMS["limit.pending"].expected.removesuffix("년"):
            return []
        return [
            step("limit.pending", m[1] + "년"),
            step("ruling.expiry", FORMS[m[2]], "limit.pending"),
        ]
    if m := re.fullmatch(
        r"(?:재판에대한)?준항고의?청구는재판(?:의고지있는날|을고지받은날)부터"
        + TIME
        + "일이내에해야한다",
        s,
    ):
        return [step("quasi.old" if year and year < 2020 else "quasi.current", m[1] + "일")]
    if m := re.fullmatch(
        r"긴급체포한피의자에게변호인이있는때에는변호인에게체포와관련한통지를체포한때부터늦어도"
        + TIME
        + "시간이내에서면으로해야한다",
        s,
    ):
        return [step("arrest.notify", m[1] + "시간")]
    if m := re.fullmatch(
        r"법원은재정신청서를송부받은때에는송부받은날부터"
        + TIME
        + r"일이내에피의자에게그사실을통지해야하고,재정신청서를송부받은날부터"
        + TIME
        + "개월이내에항고의절차에준하여결정한다",
        s,
    ):
        return [step("petition.notify", m[1] + "일"), step("petition.decide", m[2] + "개월")]
    if m := re.fullmatch(
        r"(?:법원은)?재정신청서를(?:송부)?받은날부터"
        + TIME
        + r"일이내에피의자에게(?:그사실을)?통지해야한다",
        s,
    ):
        return [step("petition.notify", m[1] + "일")]
    if m := re.fullmatch(
        r"체포적부심사청구를받은법원은체포된피의자에대한심문이종료된때부터"
        + TIME
        + r"시간이내에체포적부심사청구에대한결정을해야하며,법원의석방결정또는기각결정은심사청구후피의자에대한기소가있는경우에도해야한다",
        s,
    ):
        return [step("review.clock", m[1] + "시간"), step("review.indict", "의무")]
    if m := re.fullmatch(
        r"공범또는공동피의자의구속적부심사순차청구가수사방해의목적임이명백하더라도법원은피의자에대한심문없이그청구를기각(해서는아니된다|할수있다)",
        s,
    ):
        return [step("review.serial", "허용" if m[1] == "할수있다" else "불허")]
    if m := re.fullmatch(
        r"배심원또는예비배심원은법원의증거능력에관한심리에관여할수(없|있)으며,공판절차가개시된후새로재판에참여하는배심원또는예비배심원이있는때에는공판절차를갱신(해야한다|하지않아도된다)",
        s,
    ):
        return [
            step("jury.evidence", "불허" if m[1] == "없" else "허용"),
            step("analogy.renew", "긍정" if m[2] == "해야한다" else "부정"),
        ]
    if m := re.fullmatch(
        r"검사가피의자를적법하게체포하는경우그체포현장에서영장없이압수수색을할수있고,이때압수한물건을계속압수할필요가있는경우에는늦어도피의자를"
        + ORIGIN
        + "압수수색영장을청구해야한다",
        s,
    ):
        return [
            step("search.scene", "불필요"),
            step("search.deadline", m[1] + "시부터" + m[2] + "시간", "search.scene"),
        ]
    if m := re.fullmatch(
        r"(?:검사또는사법경찰관은형사소송법제216조제1항제2호에따라압수한물건을계속압수할필요가있는경우에는지체없이압수수색영장을청구해야한다\.이경우압수수색영장의청구는|체포현장압수물을계속압수하려면늦어도)"
        + ORIGIN
        + "(?:압수수색영장을청구)?해야한다",
        s,
    ):
        return [step("search.deadline", m[1] + "시부터" + m[2] + "시간")]
    return []
