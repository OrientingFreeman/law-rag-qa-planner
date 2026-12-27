"""Semantic projections licensed by a whole statutory sentence or a reviewed holding.

Both sides use the same parser. No exam numbers, answer keys or similarity scores
are inputs. A changed role/condition generally leaves the claim unresolved.
"""

from dataclasses import dataclass
import re

from .exam_authorities import compact, split_force
from .exam_entailment import YES, NO, relation
from .exam_structure import MEMBERS

# Equivalences are limited to grammatical variants in a complete match.
WORDS = (
    ("(倂科)", ""),
    ("(科)", ""),
    ("ㆍ", "·"),
    ("때로부터", "때부터"),
    ("날로부터", "날부터"),
    ("때에는", "때에"),
    ("경우에는", "경우에"),
    ("청구를할수있음", "청구할수있음"),
    ("사유로인하여", "사유로"),
    ("기타부수의처분", "기타부수처분"),
    ("정당한권리있는자", "정당한권리가있는자"),
    ("위조또는변조한", "위조나변조한"),
    ("위조나변조인것을", "위조나변조임을"),
    ("약식명령의청구", "약식명령청구"),
    ("정식재판의청구", "정식재판청구"),
    ("정식재판을청구한때", "정식재판청구가있는때"),
    ("정식재판청구에따른판결", "정식재판청구에의한판결"),
    ("공소의제기", "공소제기"),
    ("실효된다", "효력을잃는다"),
    ("그효력을잃는다", "효력을잃는다"),
    ("구술로써", "구술로"),
    ("서면으로써", "서면으로"),
    ("언제든지", "언제든"),
    ("범죄행위의종료된때", "범죄행위의종료한때"),
    ("범죄행위가종료한때", "범죄행위의종료한때"),
    ("선고를받은날", "선고받은날"),
)
CONTEXT = re.compile(
    r"^전(?:항|조)|제\d+(?:조|항|호)|다음각|각호|각목|전\d+조|준용|단,|다만|[.。?!①-⑳‘’“”「」]|[가-힣]라고가정"
)
NUMBER = re.compile(
    r"(?<![\d.])([1-9]\d{0,5})(시간|개월|일|주일|년)(?=을?경과하면|이내|간으로한다|이다$)"
)
POINT = re.compile(r"(공소제기|기소|선고|고지|송달)(와동시에|과동시에|후\d+(?:시간|일|개월)이내에)")
# A change in the *legal* duration is not a change to a fact, age or threshold.
PERIOD = re.compile(
    r"기간은|기간을|청구기간|시효가완성|제출기한은|신청기한은|항소제기기간|상고제기기간"
)


def normalize(text):
    s = compact(text)
    for old, new in WORDS:
        s = s.replace(old, new)
    s = re.sub(r"(?<=\d)월(?=이내|간)", "개월", s)
    s = re.sub(r"하는경우에(?=그물건)", "하는경우", s)
    s = re.sub(r"(?<=개월이내에)그몰수물", "몰수물", s)
    s = re.sub(r"(?<=하거나),(?=두개이상의형)", "", s)
    s = re.sub(r"(?<=때에),(?=법원은|검사는|피고인은)", "", s)
    # Active and nominalized allocation of a specific statutory duty.
    s = re.sub(r"^(몰수물)의(처분)은(검사)가한다$", r"\1은\3가\2하여야한다", s)
    return s


@dataclass(frozen=True)
class Proof:
    basis: str
    expected: str
    asserted: str
    verdict: str
    scope: str


def statutory(premise, claim):
    """A single differing axis is decisive only under a closed legal operator."""
    p, h = normalize(premise), normalize(claim)
    if CONTEXT.search(p) or CONTEXT.search(h) or len(p) < 8:
        return None
    if p == h:
        return Proof("equivalent", p, h, YES, p)
    a, x = split_force(p)
    b, y = split_force(h)
    if a == b and x and y:
        return Proof("modality", x, y, relation(x, y), a)
    # A grant to listed alternatives entails a grant to each member.
    # There is no converse, and the unlisted are not prohibited by silence.
    if x == "허용" and y in {"허용", "금지"}:
        for group, members in MEMBERS.items():
            if a.startswith(group):
                for actor in members:
                    if b == actor + a[len(group) :]:
                        return Proof("listed_actor", group, actor, relation(x, y), a[len(group) :])
    if x != y:
        return None
    # Fixed statutory duration, same unit and same surrounding scope.
    nums, other = list(NUMBER.finditer(a)), list(NUMBER.finditer(b))
    if len(nums) == len(other) == 1 and PERIOD.search(a):
        n, m = nums[0], other[0]
        if n[2] == m[2] and NUMBER.sub("#", a) == NUMBER.sub("#", b):
            return Proof("duration", n[0], m[0], NO, NUMBER.sub("#", a))
    # Filing at the same instant vs a later window. Never interchange a
    # deadline with a minimum duration or compare a different starting event.
    left, right = POINT.search(a), POINT.search(b)
    if (
        left
        and right
        and left[1] == right[1]
        and x == "의무"
        and POINT.sub("#", a) == POINT.sub("#", b)
    ):
        if POINT.subn("#", a)[1] == POINT.subn("#", b)[1] == 1 and ("동시에" in left[2]) != (
            "동시에" in right[2]
        ):
            return Proof("filing_time", left[0], right[0], NO, POINT.sub("#", a))
    # A constitutive trigger must not be advanced from a judgment to a request.
    trigger = r"([^.,]+?[은는])([^.,]+?청구)(에의한판결이|가)있는때에효력을잃는다"
    l, r = re.fullmatch(trigger, p), re.fullmatch(trigger, h)
    if l and r and l.groups()[:2] == r.groups()[:2] and l[3] != r[3]:
        return Proof(
            "effective_event", l[2] + (l[3] or ""), r[2] + (r[3] or ""), NO, l[1] + "효력상실"
        )
    return None


def provision_rule(unit, claim, linked):
    """Resolve an express cross-reference, default/exception or scoped term."""
    p, h = normalize(unit.text), normalize(claim)
    if unit.key == "cpa.252.1":
        return statutory(p, re.sub("^공소시효는", "시효는", h)), []
    if unit.key == "cpa.250.0":
        # The referenced duration table must also be present and verified.
        table = linked.get("cpa.249.1")
        if not table or not table.text.startswith("공소시효는 다음 기간"):
            return None, []
        p = p.replace("제249조를적용한다", "공소시효를결정한다")
        pattern = r"(.+범죄에대해서는)(무거운|가벼운)형에의하여공소시효를결정한다"
        l, r = re.fullmatch(pattern, p), re.fullmatch(pattern, h)
        if l and r and l[1] == r[1]:
            return Proof("selection", l[2], r[2], YES if l[2] == r[2] else NO, l[1]), [table]
    if "단," in p:
        # The affirmative general rule and the limited alternative must both
        # be explicit. A missing exception alone never proves contradiction.
        m = re.fullmatch(
            r"([^.,]+?[은는])([^.,]*서면으로)하여야한다\.단,(.+에서는)(구술로)할수있다", p
        )
        if m:
            subject, default, where, alternate = m.groups()
            if h == subject + "언제든" + alternate + "할수있다":
                return Proof("exception_scope", where, "언제든", NO, subject + default), []
            if h in {
                subject + where + alternate + "할수있다",
                subject + where + alternate + "할수없다",
            }:
                return (
                    Proof(
                        "exception_modality",
                        "허용",
                        split_force(h)[1],
                        relation("허용", split_force(h)[1]),
                        subject + where + alternate,
                    ),
                    [],
                )
    return None, []


# The two headnotes have been reviewed for this narrow reading. Pending cases,
# unpaired issues and other holdings never inherit the interpretation.
HEADNOTES = {"p191889.1": "2002모81", "p81638.1": "2000도5701"}


def holding_rule(unit, claim):
    if HEADNOTES.get(unit.key) != unit.ref or unit.status != "precedent_review":
        return None
    source = normalize(unit.text)
    h = normalize(claim)
    topic = "긴급체포의요건을갖추었는지여부"
    start = source.find(topic + "는")
    if start < 0:
        return None
    # Expand the immediate antecedent of 이에 관한. Restrict the police /
    # prosecutor variant to the expressly named members of the source class.
    m = re.match(
        r"(.+?판단)하여야하고,이에관한(.+?)등수사주체의판단에는"
        r"(상당한)재량의여지가있다고할것이나,(.+?경우에)그체포는위법한체포라할것",
        source[start:],
    )
    if not m:
        return None
    standard, actors, degree, condition = m.groups()
    if actors != "검사나사법경찰관":
        return None
    h = h.replace("검사또는사법경찰관", "검사나사법경찰관")
    p = statutory(standard + "하여야한다", h)
    if p:
        return p
    context = topic + "에관한" + actors + "의판단에는"
    if h.startswith(context):
        tail = h[len(context) :]
        if tail in ("어떠한재량의여지도없다", "재량의여지가전혀없다", "재량의여지가없다"):
            return Proof("discretion", degree, "없음", NO, context)
        if tail in ("상당한재량의여지가있다", "재량의여지가있다"):
            return Proof("discretion", degree, "있음", YES, context)
    condition = condition.replace("상황으로보아서도", "상황으로보아")
    for adjective, verdict in [("위법", YES), ("적법", NO)]:
        if (
            h.replace("경우라면,", "경우에").replace("경우에,", "경우에")
            == condition + "그체포는" + adjective + "한체포이다"
        ):
            return Proof("legality", "위법", adjective, verdict, condition)
    # The invalidity finding is present in only one of these two headnotes.
    invalid = re.search(
        r",([^,]+?체포는)([^,]+?체포)로서위법한체포에해당하는것이고,", source[:start]
    )
    if invalid:
        scope = invalid[1] + invalid[2]
        for adjective, verdict in [("위법", YES), ("적법", NO)]:
            if h in (
                scope + "에해당하므로" + adjective + "하다",
                scope + "로서" + adjective + "하다",
            ):
                return Proof("legality", "위법", adjective, verdict, scope)
    return None
