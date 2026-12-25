"""Compositional Korean legal propositions. Evidence must consume every input role."""

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
import re

from .exam_alignment import FRAMES
from .exam_articles import STATUTES
from .exam_knowledge import compare
from .exam_semantic import clean, ENDINGS
from .exam_match import REASONS

# Only lexical equivalents. Never remove exceptions, parties, connective particles
# or intermediate negatives. In particular, permission and obligation stay separate.
WORDS = (
    ("고소또는고발이있는", "고소또는고발있는"),
    ("그처분을한날", "그처분한날"),
    ("그처분일부터", "그처분한날부터"),
    ("그처분일로부터", "그처분한날부터"),
    ("양형이유", "양형의이유"),
    ("공소의취소", "공소취소"),
    ("제일심", "제1심"),
    ("제1심판결의선고", "제1심판결선고"),
    ("선고이전까지", "선고전까지"),
    ("날로부터", "날부터"),
    ("때로부터", "때부터"),
    ("1주일이내", "7일이내"),
    ("일주일이내", "7일이내"),
    ("재판기일", "공판기일"),
    ("재판날짜", "공판기일"),
    ("공판날짜", "공판기일"),
    ("직권에의하여", "직권으로"),
    ("직권에의해", "직권으로"),
    ("하는경우에는", "하는때에는"),
    ("한경우에는", "한때에는"),
    ("없는경우에는", "없는때에는"),
    ("있는경우에는", "있는때에는"),
    ("신청에의하여", "신청에따라"),
    ("신청에의해", "신청에따라"),
    ("에관해서는", "에관하여는"),
    ("에대해서는", "에대하여는"),
    ("에대해", "에대하여"),
    ("에관해", "에관하여"),
    ("을위해", "을위하여"),
    ("를위해", "를위하여"),
    ("하지아니한", "하지않은"),
    ("하지아니하", "하지않"),
    ("명시적인의사", "명시한의사"),
    ("명시적의사", "명시한의사"),
    ("독립적으로", "독립하여"),
    ("독자적으로", "독립하여"),
    ("스스로의직권으로", "직권으로"),
    ("서면이나구술", "서면또는구술"),
    ("열람이나등사", "열람또는등사"),
    ("압수·수색", "압수수색"),
    ("공판조서의열람", "공판조서열람"),
    ("증인에대한신문", "증인신문"),
    ("즉시항고를제기", "즉시항고"),
    ("상소를제기", "상소"),
    ("증거로사용", "증거로"),
    ("고소를제기", "고소"),
    ("이의신청을제기", "이의신청"),
    ("재심청구", "재심의청구"),
    ("정식재판청구", "정식재판의청구"),
    ("약식명령청구", "약식명령의청구"),
    ("항소심법원", "항소법원"),
)


def canonical(s):
    s = clean(s)
    for k, v in WORDS:
        s = s.replace(k, v)
    return s


# Alternate Korean subjects are licensed only for explicit disjunctive grants.
MEMBERS = {
    "피고인의배우자,직계친족,형제자매또는원심의대리인이나변호인은": (
        "피고인의배우자는",
        "피고인의형제자매는",
        "피고인의직계친족은",
        "원심의변호인은",
        "원심의대리인은",
    ),
    "검사,피고인또는변호인은": ("검사는", "피고인은", "변호인은"),
    "검사또는피고인은": ("검사는", "피고인은"),
    "피고인또는피의자는": ("피고인은", "피의자는"),
}
EXTRA = [
    (
        "허용",
        "-",
        re.compile(r"(?:하여서는아니된다|해서는안된다|해서는아니된다|하는것은허용되지않는다)$"),
    ),
    (
        "허용",
        "+",
        re.compile(r"(?:하는것은허용된다|하는것도가능하다|할수도있다|하는것이가능한것이다)$"),
    ),
    ("의무", "+", re.compile(r"(?:하여야만한다|해야만한다|할의무를진다|할의무가인정된다)$")),
    ("의무", "-", re.compile(r"(?:할의무는없다|할의무를지지않는다|하지않아도무방하다)$")),
]
TERMINALS = ENDINGS + EXTRA


def terminal(s):
    # Longest suffix prevents "할 수 없다" being read as existential "없다".
    candidates = [(m.start(), kind, sign) for kind, sign, end in TERMINALS if (m := end.search(s))]
    if candidates:
        start, kind, sign = min(candidates)
        return s[:start], kind, sign
    return s, None, None


@dataclass(frozen=True)
class Binding:
    key: str
    actor: str
    condition: str
    action: str
    mode: str
    member: bool = False


def bindings():
    for key, rule in STATUTES.items():
        kind = "의무" if rule.mode == "의무" else "허용"
        yield Binding(key, rule.actor, rule.condition, rule.action, kind)
        if rule.mode == "허용" or key == "cpa.341.2":
            for actor in MEMBERS.get(rule.actor, ()):
                yield Binding(key, actor, rule.condition, rule.action, kind, True)
    for key, (actor, condition, effect) in FRAMES.items():
        action, kind = effect.split("@")
        if kind in {"허용", "의무"}:
            yield Binding(key, actor, condition, action, kind)


def subjects(actor):
    yield actor
    if actor.endswith(("은", "는")):
        yield actor[:-1] + ("이" if actor.endswith("은") else "가")


def actions(s):
    yield s
    # Object before or after a manner adjunct, never swap two arguments.
    if m := re.fullmatch(
        r"(직권으로|서면으로|독립하여|영장없이)([가-힣]{2,12}[을를])([가-힣]{1,4})", s
    ):
        yield m[2] + m[1] + m[3]
    if s.endswith(("상소를", "즉시항고를", "이의신청을")):
        yield s[:-1]
    if s.endswith("상소"):
        yield s + "를"
    if s == "공판기일을정":
        yield "공판기일을지정"
    if s == "공판기일을변경":
        yield "공판기일변경을"


ARGUMENT = re.compile(
    r"((?:피고인|피의자|변호인|공판기일|증인신문|감정|관할|신청인|증거조사|항소장|상고장|변호사|상소|증거|재판장)(?:에게|을|를|에))(참여|소환|선임|정|지정|조사|제기|변경|신청|통지|신문)"
)
PERIOD = re.compile(r"(?<![0-9])[1-9][0-9]{0,2}(?:시간|일)(?=이내에)")
# Explicit final deadlines only, not facts assumed in a condition.
CLOCKS = {"cpa.19.2", "cpa.228.0", "cpa.259.0", "cpa.262.1", "cpa.104.0", "cpa.258.1"}


@lru_cache(maxsize=1)
def registry():
    table = defaultdict(set)
    clocks = defaultdict(set)
    for b in bindings():
        for a in subjects(b.actor):
            for c in {
                b.condition,
                b.condition.removesuffix("에는") if b.condition.endswith("때에는") else b.condition,
            }:
                for act in actions(b.action):
                    for left, right in ((a, c), (c, a)):
                        for sep in (("", ",") if left and right else ("",)):
                            text = canonical(left + sep + right + act)
                            table[(text, b.mode)].add(b)
                            # Only an atomic, case-marked object or complement can
                            # move before an explicit subject. No embedded verbs.
                            if a and not c and (m := ARGUMENT.fullmatch(act)):
                                table[(canonical(m[1] + a + m[2]), b.mode)].add(b)
                            if b.key in CLOCKS and len(PERIOD.findall(text)) == 1:
                                clocks[PERIOD.sub("#", text)].add(b)
    return table, clocks


FORMS = {
    "면소": "면소판결",
    "공소기각": "공소기각판결",
    "무죄": "무죄판결",
    "관할위반": "관할위반판결",
}
JUDGMENT = re.compile(
    r"(?:법원은)?(.+?)(?:때|경우)(?:에는|에|는)?[,]?(?:법원은)?"
    r"(?:(판결|결정)(?:로써|으로써|로|으로)(면소|공소기각|무죄|관할위반)(?:의선고)?[을를]|"
    r"(공소기각|면소|무죄|관할위반)의?(판결|결정)을)(?:선고)?"
)
BAIL = re.compile(
    r"(피고인|피의자)(?P<who>은|는|의(?:변호인|배우자|법정대리인|직계친족|형제자매|가족|동거인|고용주)[은는]|"
    r",\1의변호인·법정대리인·배우자·직계친족·형제자매·가족·동거인또는고용주는)"
    r"(?:법원에구속된\1의보석을|구속된\1의보석을법원에)청구"
)


def typed(stem, kind, sign, year):
    """Compare the disputed slot, without treating all subject changes as contradictions."""
    if kind == "의무" and sign == "+" and (m := JUDGMENT.fullmatch(stem)):
        label = m[3] or m[4]
        form = m[2] or m[5]
        if form == "결정" and label != "공소기각":
            return []
        for reason, pattern in REASONS.items():
            if re.fullmatch(pattern, m[1]):
                proposed = FORMS[label] if form == "판결" else "공소기각결정"
                row = compare("ruling." + reason, proposed, year)
                row.update(
                    alignment="structure",
                    binding=dict(
                        actor="법원",
                        condition=reason,
                        action=proposed,
                        modality=kind,
                        affirmed=True,
                    ),
                )
                return [row]
    if kind == "허용" and (m := BAIL.fullmatch(stem)):
        row = compare("standing.bail", m[1], year)
        row.update(
            alignment="structure",
            binding=dict(
                actor=m[1] + m[2],
                condition="구속",
                action="보석청구",
                modality=kind,
                affirmed=sign == "+",
            ),
        )
        if sign == "-":
            # Rephrase the comparison explicitly in terms of permission.
            row.update(
                effect=m[1] + " 보석 청구",
                claim="불허",
                expected="허용" if m[1] == "피고인" else "불허",
                matched=None if row["date_hold"] else m[1] == "피의자",
            )
        return [row]
    if kind == "허용" and re.fullmatch(
        r"피고인의법정대리인[은이]피고인의명시한의사에반(?:하여도|하더라도|해서도)피고인을위하여상소",
        stem,
    ):
        row = compare("standing.guardian", "허용" if sign == "+" else "불허", year)
        row.update(
            alignment="structure",
            binding=dict(
                actor=row["actor"],
                condition=row["condition"],
                action="상소",
                modality=kind,
                affirmed=sign == "+",
            ),
        )
        return [row]
    return []


def infer(text, year):
    # Both assertions must have explicit scopes and be independently complete.
    # No subject/condition carry-over or inference from the last clause alone.
    s = clean(text)
    pair = re.fullmatch(r"(.+?(?:하지못|하여야|해야|할수있|할수없))고,(.+)", s)
    if pair:
        ending = "다" if pair[1].endswith(("있", "없")) else "한다"
        a = atomic(pair[1] + ending, year)
        b = atomic(pair[2], year)
        if (
            a
            and b
            and a[0]["topic"] != b[0]["topic"]
            and all(x[0]["binding"]["condition"] for x in (a, b))
        ):
            return a + b
        return []
    return atomic(s, year)


def atomic(text, year):
    s = clean(text)
    if not s or any(
        x in s for x in ("@", "#", "。", ".", "①", "②", "③", "④", "⑤", "라고가정", "라는주장")
    ):
        return []
    s = s.replace("양형의이유를적어야한다", "양형의이유를기재해야한다")
    stem, kind, sign = terminal(s)
    if kind not in ("허용", "의무"):
        return []
    normalized = canonical(stem)
    table, clocks = registry()
    options = table.get((normalized, kind), set())
    if not options and (result := typed(normalized, kind, sign, year)):
        return result
    diff = None
    if not options and kind == "의무" and sign == "+" and len(PERIOD.findall(normalized)) == 1:
        options = clocks.get(PERIOD.sub("#", normalized), set())
        if options:
            diff = PERIOD.search(normalized)[0]
            if diff.endswith("시간"):
                return []
    if len(options) > 1:
        return None
    if not options:
        return []
    b = next(iter(options))
    if b.key in STATUTES:
        value = kind if sign == "+" else ("불허" if kind == "허용" else "의무없음")
    else:
        value = "긍정" if sign == "+" else "부정"
    row = compare(b.key, value, year)
    if diff:
        expected = PERIOD.search(canonical(b.condition + b.action))[0]
        row.update(
            claim=diff,
            expected=expected,
            effect="법정 기한",
            matched=None if row["date_hold"] else diff == expected,
        )
    row.update(
        alignment="structure",
        binding=dict(
            actor=b.actor or None,
            condition=b.condition or None,
            action=b.action,
            modality=kind,
            affirmed=sign == "+",
            enumerated_member=b.member,
        ),
    )
    if b.key in STATUTES:
        row["paragraph"] = STATUTES[b.key].paragraph or None
    return [row]


# For unrecognised statements, keep only bounded vocabulary and structural signals
# in frozen snapshots. Local, single-input inspection can include the text spans.
ROLE = re.compile(
    r"(?:피고인의법정대리인|피해자의법정대리인|특별사법경찰관|사법경찰관|수사기관|재판장|상고법원|항소법원|원심법원|법원|검사|피고인|피의자|변호인|법정대리인|고소권자|증인|감정인|배심원|피해자|재정신청인|고소인|신청인)(?:은|는|이|가|에게|을|를)"
)
BOUNDARY = re.compile(
    r"때에는|경우에는|한경우(?:에는|에도)?|하는경우(?:에는|에도)?|있는경우(?:에는|에도)?|없는경우(?:에는|에도)?|라면|있으면|없으면|하더라도|한하여|없는한|전까지|한때(?:에는|에도)?|할때(?:에는|에도)?|하면|때에도|경우에도|직권으로|허가없이"
)


def extract(text, *, spans=False):
    s = clean(text)
    stem, kind, sign = terminal(s)
    ends = list(BOUNDARY.finditer(stem))
    start = ends[-1].end() if ends else 0
    roles = list(ROLE.finditer(stem))

    def part(m):
        if m[0].endswith("에게"):
            return "recipient"
        if m[0][-1] in "을를":
            return "object"
        return "subject"

    def name(m):
        return m[0].removesuffix("에게") if part(m) == "recipient" else m[0][:-1]

    candidates = [
        m
        for m in roles
        if part(m) == "subject"
        and (
            m.start() >= start
            or m.start() == 0
            and (m[0][-1] in "은는" or stem[m.end() : start] in {"직권으로", "허가없이"})
        )
    ]
    subject = candidates[0] if len(candidates) == 1 else None
    shape = dict(
        actor=name(subject) if subject else None,
        roles=[
            dict(role=part(m), entity=name(m), in_condition=m.start() < start and m != subject)
            for m in roles
        ],
        modality=kind,
        affirmed=sign == "+" if sign else None,
        has_condition=bool(start),
        compound=bool(re.search(r"다[.。]|다만|하며,|하고,|있고,|없고,", stem)),
    )
    if spans:
        condition, action = stem[:start], stem[start:]
        if subject and subject.start() >= start:
            action = stem[start : subject.start()] + stem[subject.end() :]
        elif subject:
            condition = condition[subject.end() :]
        action = action.strip(",")
        shape.update(
            condition=condition or None,
            action=action if kind and action else None,
            ending=s[len(stem) :] or None,
        )
    return shape
