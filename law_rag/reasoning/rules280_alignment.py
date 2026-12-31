"""278. Consume the whole assertion. Keep omission, reversal and qualification distinct."""

from dataclasses import dataclass
import re
from .rules280_concepts import compact


@dataclass(frozen=True)
class Frame:
    facts: tuple
    target: str
    sign: bool


# Independent fact clauses may move. Do not discard unknown conditions or tails.
CLAUSES = {
    "standing": [
        ("incapable", r"(?:형법상)?(?:책임무능력자|책임능력이없는사람)(?:에게도|에게는|도|는|가)"),
    ],
    "dismissal": [
        ("condition_claim", r"소송능력은소송조건이(?:므로|어서)"),
        (
            "charged_incapable",
            r"(?:소송능력이없는(?:사람|자|피고인)|소송무능력자)(?:에대하여|에대해)(?:공소를?제기한경우|기소한때)",
        ),
    ],
    "retainer": [
        ("chosen", r"피고인이(?:스스로|직접)선임한(?:사선)?변호인(?:에게|이)"),
        (
            "breach",
            r"(?:변호사법상)?수임제한(?:규정)?을위반(?:한위법이있다고하더라도|하였더라도|했더라도|한경우)",
        ),
        ("ordinary", r"(?:다른|달리)?특별한사정이(?:없는한|없다면)"),
    ],
    "choice": [
        ("offence", r"반의사불벌죄(?:에있어서|에서는?|의경우)"),
        ("victim", r"(?:미성년자인|미성년|성년인)?피해자[는가]"),
        ("capable", r"의사능력이(?:있으면|있다면|있더라도|있는경우|있는)"),
        ("personally", r"단독으로는?"),
        (
            "no_punishment",
            r"(?:(?:피의자|피고인)에대한)?(?:처벌을희망하지않는다는의사표시|처벌불원의(?:사표시|의사표시))를?",
        ),
        ("withdraw", r"(?:처벌을희망하는의사표시|처벌희망의사표시)의철회를?"),
        ("request", r"처벌을희망하는의사표시를?(?!의철회)"),
    ],
    "record": [
        ("counsel", r"변호사가"),
        ("advisory", r"(?:피고인|의뢰인)에대한법률자문(?:과정에|과정에서|을위해)작성(?:하여|해)"),
        ("sent", r"(?:피고인|의뢰인)에게(?:전송한|보낸)전자문서를"),
        ("print", r"(?:출력|인쇄)한법률의견서는"),
    ],
    "jury": [
        ("court", r"제?1심(?:법원이|재판부가)"),
        ("eligible", r"(?:국민의형사재판참여에관한법률상)?국민참여재판대상(?:인)?사건의피고인에게"),
        ("omission", r"(?:국민참여재판을원하는지|희망여부를)확인하지(?:아니한|않은)채"),
        (
            "ordinary_trial",
            r"통상의공판절차(?:에따라|로)재판을(?:진행하여유죄를인정하였더라도|(?:진행)?했더라도|진행한경우)",
        ),
        ("appeal", r"항소심에서"),
        ("notice", r"피고인에게국민참여재판(?:절차)?에관하여충분히안내하고"),
        ("time", r"(?:그희망여부에관하여)?숙고할수있는상당한시간을부여(?:하였으며|하고)"),
        ("deliberation", r"피고인[이도](?:그에따라)?숙고한후"),
        ("opt_out", r"국민참여재판을원하지(?:않는다고|아니한다고)하면서"),
        ("waiver", r"제?1심의절차적위법을문제삼지않겠다는의사를명백히(?:밝혔다면|표시한경우)"),
    ],
}

# The terminal verb encodes the sign of the requested legal effect, not its truth.
EFFECTS = {
    "standing": (
        "possible",
        r"(?:형사소송법상)?(?:당사자능력|피고인능력)(?:을|이)",
        r"가질수있다|인정될수있다",
        r"가질수없다|인정될수없다",
    ),
    "dismissal": (
        "must_dismiss",
        r"(?:법원은)?공소기각(?:의)?결정을",
        r"해야한다|하여야한다",
        r"할필요가없다|할의무가없다",
    ),
    "retainer": (
        "void",
        r"(?:그)?(?:소송|공판)절차[가는]",
        r"무효(?:로된다|이다|라고볼수있다)",
        r"무효(?:로된다고볼수(?:는)?없다|라고볼수없다|가되지않는다|가아니다)",
    ),
    "choice": ("alone", r"", r"할수있다", r"할수없다|할수없고법정대리인의동의가있어야한다"),
    "record": (
        "routine",
        r"업무상(?:필요로작성한)?통상문서에",
        r"해당한다",
        r"해당하지(?:않는다|아니한다)",
    ),
    "jury": ("cured", r"(?:제?1심의)?공판절차상하자[는가]", r"치유된다", r"치유되지않는다"),
}


def align(name, text, audit):
    s = compact(text)
    target, prefix, yes, no = EFFECTS[name]
    m = re.search("(?:" + prefix + ")(?:(?P<yes>" + yes + ")|(?:" + no + "))$", s)
    if not audit.test("effect", m, target=target):
        return
    rest = s[: m.start()]
    facts = []
    while rest:
        found = [(k, v.end()) for k, pattern in CLAUSES[name] if (v := re.match(pattern, rest))]
        if not audit.test(
            "alignment", len(found) == 1 and found[0][0] not in facts, consumed=len(facts)
        ):
            return
        k, n = found[0]
        facts.append(k)
        rest = rest[n:]
    if name == "jury":
        order = [k for k, _ in CLAUSES[name] if k in facts]
        if not audit.test("chronology", facts == order):
            return
    if name == "choice":
        if not audit.test(
            "scope",
            len(set(facts) & {"withdraw", "no_punishment", "request"}) == 1
            and "request" not in facts,
        ):
            return
    return Frame(tuple(facts), target, m["yes"] is not None)
