"""Scope selection, controlled Korean predicates and conservative answer assembly."""

from dataclasses import dataclass
import re

from .exam_facts import FACTS


@dataclass(frozen=True)
class Task:
    scope: str
    form: str
    positive: bool = True


def clean(s):
    return re.sub(r"[\s｢｣「」‘’]", "", s).translate(str.maketrans("ㆍ․", "··")).rstrip("。.")


# Separate truth of a proposition from the property requested by the question.
TASKS = (
    (r"소송행위의대리중(?:형사소송법상)?허용되는것만을모두고른것은", Task("agency", "set")),
    (
        r"(?:형사소송법이)?명시적으로규정하고있는검사의권한에속하지않는것은",
        Task("prosecutor", "single", False),
    ),
    (
        r"(?:형사소송법상제도나이념중)?헌법에직접적인명문규정이없는것을모두고른것은",
        Task("constitution", "set", False),
    ),
    (
        r"(?:대한민국)?헌법에서(?:형사절차와관련하여)?명시적으로규정하고있는것만을모두고(?:르면|른것은)",
        Task("constitution", "set"),
    ),
    (r"공판준비절차에서행할행위에해당하지않는항목의개수는", Task("preparation", "count", False)),
    (r"공소기각판결을해야하는경우는모두몇개인가", Task("dismissal", "count")),
    (r"재심의?사유에해당하지않는것은", Task("retrial", "single", False)),
    (r"엄격한증명의대상이되는것만을모두고른것은", Task("strict", "set")),
    (r"당연히증거능력이있는서류만을모두고른것은", Task("document", "set")),
    (
        r"형사소송법제315조에규정된당연히증거능력있는서류에해당하는것\(○\)과해당하지않는것\(×\)을바르게연결한것은",
        Task("document", "vector"),
    ),
    (
        r"[^?]{0,70}설명(?:으로|중)옳은것\(○\)과옳지않은것\(×\)을바르게(?:연결|표시)한것은",
        Task("general", "vector"),
    ),
    (r"설명중옳은항목의개수는", Task("general", "count")),
    (r"간이공판절차에대한설명으로옳지않은것은", Task("simplified", "single", False)),
)


def task(stem):
    question = clean(stem).split("?")[0].removeprefix("다음중").removeprefix("다음")
    return next((t for p, t in TASKS if re.fullmatch(p, question)), None)


def select(t, q, units):
    """No elimination. Require all components and a unique, valid encoding."""
    if any(u["truth"] is None for u in units):
        return None, "incomplete_" + t.form
    if not units or q["extra"].strip():
        return None, "context_review"
    truth = [u["truth"] for u in units]
    options = [re.sub(r"\s+", "", o["body"]) for o in q["options"]]
    if t.form in ("count", "vector") and (
        not q["passage"].strip() or any(u.get("origin") != "passage" for u in units)
    ):
        return None, "context_review"
    if t.form == "single":
        if (
            q["passage"].strip()
            or len(units) != len(options)
            or len(q["units"]) != len(options)
            or any(
                unit["kind"] != "option"
                or unit["label"] != str(o["position"])
                or unit["body"] != o["body"]
                for unit, o in zip(q["units"], q["options"])
            )
        ):
            return None, "context_review"
        matches = [i for i, v in enumerate(truth, 1) if v is t.positive]
    else:
        if t.form == "set":
            if not q["passage"].strip():
                return None, "context_review"
            labels = [u["label"] for u in q["units"] if u["kind"] == "statement"]
            if (
                len(labels) != len(units)
                or len(labels) != len(q["units"])
                or labels != list("ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ"[: len(units)])
            ):
                return None, "combination_review"
            target = frozenset(k for k, v in zip(labels, truth) if v is t.positive)
            parsed = [v.split(",") for v in options]
            if any(len(set(v)) != len(v) or not set(v) <= set(labels) for v in parsed):
                return None, "combination_review"
            choices = list(map(frozenset, parsed))
        elif t.form == "vector":
            if any(not re.fullmatch("[○×]{" + str(len(units)) + "}", v) for v in options):
                return None, "combination_review"
            target = "".join("○" if v else "×" for v in truth)
            choices = options
        else:
            if any(not re.fullmatch(r"[0-9]{1,2}개", v) for v in options):
                return None, "combination_review"
            target = truth.count(t.positive)
            choices = [int(v[:-1]) for v in options]
            if max(choices) > len(units):
                return None, "combination_review"
        if len(set(choices)) != len(choices):
            return None, "combination_review"
        matches = [i for i, v in enumerate(choices, 1) if v == target]
    return (matches[0], "candidate") if len(matches) == 1 else (None, "combination_review")


# Closed alternations only. A matched suffix is removed once, never from a condition.
SUFFIXES = {
    "허용": (
        "할수있다|하는것이허용된다|하는것이가능하다|할수없는것은아니다|하지못하는것은아니다",
        "할수는?없다|하지못한다|할수있다고할수없다|하는것이허용되지않는다|하여서는안된다",
    ),
    "허용성": (
        "허용된다|가능하다|금지되지않는다|금지되지아니한다",
        "금지된다|불가능하다|허용되지않는다|허용되지아니한다",
    ),
    "의무": (
        "해야한다|하여야한다|할의무가있다|하지않으면안된다|하지아니하면아니된다",
        "하지않아도된다|할의무가없다|할필요가없다|하지아니하여도된다",
    ),
    "인정": (
        "인정된다|인정될수있다|인정할수있다",
        "인정되지않는다|인정되지아니한다|인정될수없다|인정할수없다|부정된다",
    ),
    "해당": (
        "해당한다|해당된다|해당한다고볼수있다",
        "해당한다고볼수없다|해당하지않는다|해당하지아니한다|해당되지않는다",
    ),
    "존재": ("있다|없는것은아니다", "없다|있지않다"),
    "적용": ("적용된다|적용된다할것이다", "적용되지않는다|적용되지아니한다"),
    "가능": ("될수있다|될수없는것은아니다", "될수없다|될수는없다"),
    "필요": ("요한다|필요하다", "요하지않는다|요하지아니한다|필요하지않다|필요없다"),
    "침해": ("반한다|위반된다|위배된다", "반하지않는다|반하지아니한다|위반되지않는다"),
    "판단": ("이다|이라할수있다|이라고할수있다", "이아니다|이라할수없다|이라고할수없다"),
    "효력": ("미친다", "미치지않는다|미치지아니한다"),
    "성립": ("된다|되는것이다", "되지않는다|되지아니한다|되는것[이은]아니다"),
    "가능성": ("을수있다", "을수없다"),
}
ENDINGS = [
    (name, sign, re.compile("(?:" + p + ")$"))
    for name, pair in SUFFIXES.items()
    for sign, p in zip(("+", "-"), pair)
]
# Lexical alternatives preserve subject, quantity, modality and scope.
ALIASES = (
    ("공소제기이후", "공소제기후"),
    ("기소후", "공소제기후"),
    ("제일심", "제1심"),
    ("제1심판결의선고", "제1심판결선고"),
    ("대해서는", "대하여는"),
    ("대해", "대하여"),
    ("대하여서는", "대하여는"),
    ("관해서는", "관하여는"),
    ("관해", "관하여"),
    ("아니하더라도", "않더라도"),
    ("구속적부심사절차", "구속적부심사"),
    ("체포적부심사절차", "체포적부심사"),
    ("압수·수색", "압수수색"),
    ("열람·등사", "열람등사"),
)


def lex(s):
    for a, b in ALIASES:
        s = s.replace(a, b)
    return s


@dataclass(frozen=True)
class Relation:
    key: str
    refs: str
    positive: bool
    actor: str
    condition: str
    effect: str
    since: int
    until: int
    pattern: re.Pattern


def load_relations():
    scope = None
    output = {}
    for line in FACTS.strip().splitlines():
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            scope = line[1:-1]
            continue
        name, refs, sign, actor, condition, effect, expression = line.split()
        key = "relation." + scope + "." + name
        if sign not in ("+", "-") or key in output:
            raise ValueError(key)
        refs, _, period = refs.partition(":")
        since, until = map(int, (period or "2011-2026").split("-"))
        if not 2011 <= since <= until <= 2026 or not scope:
            raise ValueError(key)
        # Use the same dictionary on input and grammar literals.
        pattern = lex(expression)
        if "@" in pattern and pattern.rsplit("@", 1)[1] not in SUFFIXES:
            raise ValueError(pattern)
        output[key] = Relation(
            key,
            refs.replace("+", " "),
            sign == "+",
            actor,
            condition,
            effect,
            since,
            until,
            re.compile(pattern),
        )
    return output


RELATIONS = load_relations()
INDEX = {}
for item in RELATIONS.values():
    scope = item.key.split(".")[1]
    INDEX.setdefault(scope, []).append(item)


# Each role must be present once, with a case marker. Move only complete
# constituents, never individual nouns or negation across a condition.
ROLE_PATTERNS = {
    "guardian": (
        r"피해자의?법정대리인(?:은|이)",
        r"(?:그)?(?:피해자|피해자본인|본인)의?고소권이(?:이미)?소멸(?:해도|하여도|하더라도|한경우에도)",
        r"(?:독립하여|독립적으로)?고소(?:권을행사)?@허용",
    ),
    "bail_days": (
        r"법원(?:은|이)",
        r"특별한사정이(?:없는한|없으면|없다면)",
        r"보석청구를받은날(?:로)?부터(?:7일|일주일|1주일)이내에(?:그에관한|보석여부를)?결정(?:을)?@의무",
    ),
    "bail_new": (
        r"법원(?:은|이)",
        r"(?:피고인에대한)?새로운중요(?:한)?증거가발견되었다는(?:사정|이유)만으로",
        r"보석을취소@허용",
    ),
    "own_evidence": (
        r"법원(?:은|이)",
        r"(?:직권으로|당사자의신청이없어도|당사자의신청없이)",
        r"증거(?:를조사|조사를?)@허용",
    ),
    "hearing_date": (r"재판장(?:은|이)", r"직권으로", r"공판기일을변경@허용"),
    "victim": (
        r"(?:해당사건의)?피해자(?:는|가)",
        r"소송(?:이)?계속(?:중인경우|중에는|중인때에는)",
        r"(?:재판장에게소송기록의?(?:열람또는등사|열람등사)를|소송기록의?(?:열람또는등사|열람등사)를재판장에게)신청@허용",
    ),
    "bail_forfeit": (
        r"법원(?:은|이)",
        r"보석(?:을)?취소(?:한후에도|후에도|한뒤에도)",
        r"별도로(?:보석)?보증금(?:의)?몰수결정을@허용",
    ),
    "simple_order": (
        r"법원(?:은|이)",
        r"피고인이공판정에서공소사실을자백(?:한때에는|한경우|하면)",
        r"(?:해당|그)공소사실에한하여간이공판절차로심판할것을결정@허용",
    ),
    "petition_notice": (
        r"법원(?:은|이)",
        r"재정신청서를송부받은(?:때에는|경우)",
        r"송부받은날(?:로)?부터10일이내에피의자(?:외에|뿐만아니라)재정신청인에게도그사유를통지@의무",
    ),
    "inform": (
        r"재판장(?:은|이)",
        r"형을선고(?:하는경우|할때|할때에는)",
        r"피고인에게상소(?:할)?기간과상소할법원을고지@의무",
    ),
    "appeal_benefit": (
        r"피고인(?:은|이)",
        r"적법한(?:면소판결|공소기각판결)에대하여",
        r"무죄를(?:주장하며|주장하여|이유로)상소@허용",
    ),
    "reject_warrant": (
        r"검사(?:는|가)",
        r"지방법원판사가구속영장청구를기각(?:하면|한경우|한때에는)",
        r"(?:그결정에대하여)?항고또는준항고로불복@허용",
    ),
}


def role_patterns():
    for name, (actor, condition, action) in ROLE_PATTERNS.items():
        key = "relation.general." + name
        if key not in RELATIONS or action.split("@")[-1] not in SUFFIXES:
            raise ValueError(key)
        for left, right in ((actor, condition), (condition, actor)):
            yield key, re.compile(f"(?:{left}),?(?:{right}),?(?:{action})")


ROLES = tuple(role_patterns())


def resolve(s, scope):
    lexical = lex(clean(s))
    if "@" in lexical:
        return set()
    readings = [(lexical, "+")]
    for mode, sign, ending in ENDINGS:
        if m := ending.search(lexical):
            readings.append((lexical[: m.start()] + "@" + mode, sign))
    found = {
        (item.key, sign)
        for item in INDEX.get(scope, ())
        for text, sign in readings
        if item.pattern.fullmatch(text)
    }
    if scope == "general":
        found.update(
            (key, sign)
            for text, sign in readings
            for key, pattern in ROLES
            if pattern.fullmatch(text)
        )
    return found


def clauses(s):
    """Split independent assertions. Leave conditionals and disjunctions intact."""
    # Keep whole-clause templates with their own tests for linked facts.
    if m := re.fullmatch(r"(.+할수(?:있|없))(?:고|으며),(.+)", s):
        left, right = m[1] + "다", m[2]
        if resolve(left, "general") or resolve(right, "general"):
            return [left, right]
    return re.split(r"(?<=다)[.。](?:그리고|또한)?", s)
