"""290. Identify the actor, act and requested effect before testing capacity or time."""

import re
from .cases286_evidence import complete, source
from .compound_tree import Formula, atom, both
from .rules280_concepts import compact
from .rules280_sources import CASES, Passage

CAPACITY = Passage(
    "p85349",
    "6cb3d42f214b2f60de73ef71f5beee8a2087990c4c9b886829ee04b35f463631",
    "고소능력",
    (
        "고소능력은피해를받은사실을이해하고",
        "사실상의의사능력으로충분",
        "민법상의행위능력이없는자라도",
        "고소능력이인정",
    ),
    "factual_capacity",
)
COMPLAINT = Passage(
    "p99827",
    "07da014901ed8411a8aa5844e325215b8e3e11992e6397c0ec402635d42b23d2",
    "고소",
    (
        "고소는범죄의피해자등이수사기관에대하여",
        "범죄사실을신고하고범인의소추처벌을구하는의사",
    ),
    "request_in_complaint",
)
CONSENT = Passage(
    "p104616",
    "be48dd68faec4208f15e1cc3b8c2a33d1f721dfe23bc74d7fb9fa6f08e0f6f69",
    "증거동의",
    (
        "증거동의의의사표시는증거조사가완료되기전까지",
        "취소또는철회할수있으나",
        "증거조사가완료된뒤에는취소또는철회가인정되지",
    ),
    "consent_deadline",
)
ACTS = {
    "처벌을희망하는의사표시": "request",
    "처벌희망의사표시": "request",
    "처벌을희망하지않는다는의사표시": "refuse",
    "처벌불원의사표시": "refuse",
    "처벌을희망하는의사표시의철회": "withdraw",
    "처벌희망의사표시의철회": "withdraw",
    "고소": "complaint",
}
ROLE = r"(?:미성년자인|미성년|성년인)?피해자[가는]"
ABLE = r"의사능력이(?:있더라도|있는경우|있으면|있다면)"
PERSONAL = r"단독으로는?"
OFFENCE = r"반의사불벌죄(?:에있어서|에서는?|의경우)"
CLAIM = re.compile(
    OFFENCE
    + rf"(?:{ROLE}{ABLE}|의사능력이있는{ROLE})(?P<before>{PERSONAL})?"
    + rf"(?P<act>{'|'.join(ACTS)})를?(?P<after>{PERSONAL})?"
    + r"할수(?P<sign>있다|없다|없고법정대리인의동의가있어야한다|있고법정대리인의동의가필요없다)"
)
TIMING = re.compile(
    r"(?P<act>고소는|반의사불벌죄에서처벌희망의사표시는|증거동의는)(?P<limit>제1심판결선고|증거조사완료)(?P<when>전까지|후에도)(?P<verb>취소|철회)할수(?P<sign>있다|없다)"
)


def timing(book, q, m):
    act = m["act"]
    if act == "증거동의는" and m["limit"] == "증거조사완료":
        sources = [source(book, CONSENT), book.law("318.1", "동의한서류또는물건")]
    elif (
        act != "증거동의는"
        and m["limit"] == "제1심판결선고"
        and m["verb"] == ("취소" if act == "고소는" else "철회")
    ):
        sources = [book.law("232.1", "제1심판결선고전까지취소")]
        if act != "고소는":
            sources.append(book.law("232.3", "처벌을희망하는의사표시의철회.{0,12}준용"))
    else:
        return [], dict(stop="different_act_or_deadline")
    value = (m["sign"] == "있다") == (m["when"] == "전까지")
    paths = complete(
        q,
        "declaration_deadline",
        Formula(atom("within_limit")),
        [("within_limit", value, sources)],
        frame=m.groupdict(),
        basis="time_limit",
    )
    return paths, dict(stop="proved" if paths else "authority", action=act)


def intent(book, q):
    if q.day != book.day or q.context or q.hold or q.goal or q.topic:
        return [], dict(stop="scope")
    text = compact(q.text)
    if m := TIMING.fullmatch(text):
        return timing(book, q, m)
    m = CLAIM.fullmatch(text)
    if not m or bool(m["before"]) == bool(m["after"]):
        return [], dict(stop="parse")
    act = ACTS[m["act"]]
    sources = [source(book, CASES["personal"])]
    if act in ("refuse", "withdraw"):
        sources.append(source(book, CASES["withdrawal"]))
        basis = "express_holding"
    else:
        # A valid victim complaint is one way to request punishment. This
        # defeats an absolute incapacity/consent claim, not a claim about the
        # effectiveness of a particular report or a later retraction.
        sources.extend(
            [
                book.law("223.0", "피해자는고소할수있다"),
                book.law("225.1", "법정대리인은독립하여고소할수있다"),
                source(book, CAPACITY),
            ]
        )
        basis = "personal_complaint"
        if act == "request":
            sources.extend(
                [
                    source(book, COMPLAINT),
                    book.law("237.1", "서면또는구술로써검사또는사법경찰관"),
                ]
            )
            basis = "complaint_as_witness"
    sign = m["sign"]
    facts = [("can_act_alone", sign.startswith("있"), sources)]
    if "동의" in sign:
        facts.append(("guardian_consent", sign.endswith("필요없다"), sources))
    formula = Formula(
        both(*(atom(k) for k, _, _ in facts)) if len(facts) > 1 else atom(facts[0][0])
    )
    paths = complete(
        q,
        "victim_capacity",
        formula,
        facts,
        basis=basis,
        action=act,
        actor="capable_victim",
    )
    return paths, dict(stop="proved" if paths else "authority", action=act, basis=basis)
