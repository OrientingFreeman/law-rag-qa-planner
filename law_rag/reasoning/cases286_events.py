"""281. Typed event observations, separated by allegation and source span."""

from dataclasses import dataclass
from datetime import date
import re
import unicodedata

from .exam_live import digest

PERSON = r"[甲乙丙丁戊己庚辛壬癸A-Z]"
WHEN = r"\d{4}[.년]\d{1,2}[.월](?:\d{1,2}[.일]|[상중하]순)경?"
MONEY = r"(?:[1-9]\d*억)?[1-9]\d*(?:천)?만?원|[1-9]\d*억원"
VERBS = re.compile(
    "설정|전매|말소|기망|편취|공모|수수|대여|개설|교부받아|교부|강취|녹음|폭행|제출|통화"
)


def clean(text):
    return re.sub(r"[\s「」]|(?<=\d),(?=\d{3}(?:\D|$))", "", unicodedata.normalize("NFC", text))


@dataclass(frozen=True, order=True)
class Moment:
    year: int
    month: int
    day: int
    precision: str


def moment(token):
    year, month, last = re.split("[.년월]", token.rstrip(".일경"))
    day = {"상순": 1, "중순": 11, "하순": 21}.get(last)
    point = date(int(year), int(month), day if day else int(last))
    return Moment(point.year, point.month, point.day, last if day else "day")


@dataclass(frozen=True)
class Observation:
    source: str
    people: tuple
    times: tuple
    acts: tuple
    amounts: tuple
    places: tuple


def observe(text):
    s = clean(text)
    try:
        times = tuple(moment(t) for t in re.findall(WHEN, s))
    except ValueError:
        return None
    return Observation(
        digest(text),
        tuple(dict.fromkeys(re.findall(PERSON, s))),
        times,
        tuple((m[0], m.span()) for m in VERBS.finditer(s)),
        tuple(re.findall(MONEY, s)),
        tuple(re.findall(r"[A-Z]병원|승용차안|장소불상지|○○역근처|자신의집", s)),
    )


@dataclass(frozen=True)
class Event:
    actor: str
    other: str
    action: str
    target: str
    object: str
    purpose: str
    facts: Observation


def event(text):
    """Bind all material roles. A suffix or a qualification outside the grammar is a veto."""
    s = clean(text).removesuffix(".")
    # Normalize bounded predicate variants before parsing. Do not rewrite
    # negatives or collapse different transfers into the same action.
    for original, canonical in (
        ("근저당권을설정해주고", "근저당권을설정해주어"),
        ("소유권이전등기를마쳐줄", "소유권이전등기를넘겨줄"),
        ("속여서", "기망하여"),
        ("공모해", "공모하여"),
        ("실질운영자", "실제운영자"),
        ("면허증을빌려주었다", "면허증을대여하였다"),
        ("승용차내에서", "승용차안에서"),
        ("전화상으로", "전화로"),
    ):
        s = s.replace(original, canonical)
    s = re.sub("했다$", "하였다", s)
    facts = observe(text)
    if not facts or not facts.times or list(facts.times) != sorted(facts.times):
        return

    def build(actor, other, act, target, obj, purpose):
        if actor != other and actor != target:
            return Event(actor, other, act, target, obj, purpose, facts)

    p, t, m = PERSON, WHEN, "(?:" + MONEY + ")"
    if a := re.fullmatch(
        rf"({p})[이가]{t}(?:토지거래허가구역내)?토지를({p})에게미등기전매한후({p})에게근저당권을설정해주어{m}의이득을취하였다",
        s,
    ):
        if a[2] != a[3] and a[1] != a[3]:
            return build(a[1], a[3], "encumber", a[2], "land", "security_after_sale")
    if a := re.fullmatch(
        rf"({p})[이가]{t}근저당권을말소하여소유권이전등기를넘겨줄의사나능력이없음에도({p})[을를]기망하여{m}의매매대금을편취하였다",
        s,
    ):
        return build(a[1], a[2], "deceive", a[2], "price", "obtain_payment")
    period = rf"{t}부터{t}까지(?:총)?[1-9]\d*회에걸쳐"
    if a := re.fullmatch(
        rf"공무원인({p})[이가]여행업자({p})[과와]공모하여탐방행사의여행경비를부풀려과다청구하는방법으로학부모들을기망하여{period}{m}을편취하였다",
        s,
    ):
        return build(a[1], a[2], "overbill", "parents", "trip_fees", "obtain_payment")
    if a := re.fullmatch(
        rf"공무원인({p})[이가]자신에게탐방행사를맡겨준사례금명목으로{period}({p})로부터{m}의뇌물을수수하였다",
        s,
    ):
        return build(a[1], a[2], "accept", "office", "gratuity", "reward")
    if a := re.fullmatch(
        rf"의사인({p})[이가]{t}부터{t}까지({p}병원)의실제운영자인({p})에게월{m}을받고의사면허증을대여하였다",
        s,
    ):
        return build(a[1], a[3], "lend_license", a[2], "license", "nominal_practice")
    if a := re.fullmatch(
        rf"(?:의사가아닌자는병원을개설할수없음에도)?의사인({p})[은는]의사면허가없는({p})[과와]공모하여병원을\1명의로개설하기로하였다[.]이에따라\2[은는]{t}\1명의로({p}병원)을개설하였다",
        s,
    ):
        return build(a[1], a[2], "joint_open", a[3], "clinic", "nominal_practice")
    mass = r"[1-9]\d*(?:[.]\d+)?g|0[.]\d*[1-9]\d*g"
    if a := re.fullmatch(
        rf"({p})[이가]{t}\1의승용차안에서({p})에게필로폰약?(?:{mass})을교부하였다", s
    ):
        return build(a[1], a[2], "deliver", a[2], "drug", "transfer")
    if a := re.fullmatch(
        rf"({p})[이가]{t}장소불상지에서전화로({p})에게필로폰(?:{mass})을구해주겠다고속여{t}○○역근처에서\2로부터필로폰대금{m}을교부받아편취하였다",
        s,
    ):
        return build(a[1], a[2], "deceive", a[2], "drug_price", "obtain_payment")
