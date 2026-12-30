"""Diagnose independent legal changes. A changed slot alone is not a refutation."""

import re
from .exam_claims import ROLES, MEASURE, BOUND
from .exam_elements import elements
from .exam_modality import standard, predicate
from .exam_doctrine import DANGER, FACT, BACK
from .exam_contradictions import FIXED, THRESHOLD, compare_rule, closed_actor
from .exam_scope_pairs import predicate_pair
from .rebuttal_search import terminal, UNIVERSAL

AXES = (
    "actor",
    "object",
    "effect",
    "modality",
    "period",
    "time",
    "condition",
    "exception",
    "scope",
    "causation",
)
PARTY = re.compile(rf"({ROLES})(?:에게|에대하여|을|를)")
EFFECT = re.compile("무효|유효|취소|기각|각하|면소|인용|효력|상실|배제|인정|위배|허용|불허")
TIME = re.compile(
    r"(?:제\d+심|공소제기|선고|송달|고지|체포|구속|기소|판결)(?:의)?(?:이전|이후|전|후)|즉시|지체없이"
)
NECESSITY = re.compile("경우에만|때에만|한하여|경우에는|때에는|하려면|없이는|아니면")
LINK = re.compile("으로인하여|때문에|이므로|하므로|따라서|인과관계|원인으로")
BLOCK = re.compile(
    r"전\d*항|전조|각호|다음각|준용|단서|본문|삭제|그러하지|그경우|이경우|주장|인용한|[.?!①-⑳“”‘’「」]"
)
NEGATIVE = re.compile("아니|않|없|못하|위반|금지|무효|부정")


def signature(text):
    e = elements(text)
    s = standard(text)
    return dict(
        actor=e.actors,
        object=(tuple(PARTY.findall(s)), e.objects),
        effect=(tuple(EFFECT.findall(s)), terminal(s)[1] if not e.mode else ""),
        modality=e.mode,
        period=tuple(MEASURE.findall(s)),
        time=(e.timing, tuple(TIME.findall(s))),
        condition=(e.positive, e.negative, tuple(NECESSITY.findall(s))),
        exception=e.exceptions,
        scope=tuple(BOUND.findall(s)),
        causation=tuple((s[: m.start()], m[0], s[m.end() :]) for m in LINK.finditer(s)),
    )


def differences(source, claim):
    left, right = signature(source), signature(claim)
    return [k for k in AXES if left[k] != right[k]]


def immediate(text):
    """Align only a complete event and its immediate effect on a named object."""
    m = re.fullmatch(
        r"([가-힣]{2,22})(?:가|이)(발생|종료|소멸|확정|취소)(?:하는|한|되는|된)경우에(?:는|도)([가-힣]{2,15})[이가은는]즉시(?:그)?효력을(상실|취득)(한다|하지않는다|하는것은아니다)",
        text,
    )
    if m and not NEGATIVE.search(m[1] + m[3]):
        return m.groups()[:-1], m[5] == "한다"


# A deadline by procedural instance is ordered. An earlier deadline does not
# by itself exclude exercising the right before that earlier date.
CUTOFF = re.compile(
    r"([가-힣]{2,18}[은는])(?:사실심의마지막단계인)?제([1-3])심(판결|결정)의?(선고|고지)전까지([가-힣]{2,16})할수있다"
)


def deadline(source, claim):
    left, right = CUTOFF.fullmatch(source), CUTOFF.fullmatch(claim)
    if not left or not right or left[1] != right[1] or left.groups()[2:] != right.groups()[2:]:
        return
    if "단계인" in source or any(
        v in left[1] + left[5] for v in ("예외", "아니", "다만", "경우", "이후", "제외", "한하여")
    ):
        return
    if int(right[2]) > int(left[2]):
        return "later_cutoff", False


def compare(source, claim):
    """Accept only a complete matched relation. Silence and mere differences defer."""
    a, b = standard(source), standard(claim)
    if min(len(a), len(b)) < 9 or any(
        p.search(v) for v in (a, b) for p in (DANGER, FACT, BACK, BLOCK)
    ):
        return
    if a == b:
        return "same_text", True
    if any(
        UNIVERSAL.search(v) or re.search("다만|그렇지만|예외|특별한사정|제외|불구하고", v)
        for v in (a, b)
    ):
        return
    if cutoff := deadline(a, b):
        return cutoff
    x, y = immediate(a), immediate(b)
    if x and y and x[0] == y[0]:
        return "immediate_effect", x[1] == y[1]
    if FIXED.fullmatch(a) and (FIXED.fullmatch(b) or THRESHOLD.fullmatch(b)):
        return compare_rule(a, b)
    if exclusive := closed_actor(a, b):
        return exclusive
    if "한하여" in a + b or "경우에만" in a + b:
        return
    # Inflections can vary, but the entire action and all conditions must stay identical.
    x, y = predicate(a), predicate(b)
    if x.mode and y.mode and x.body == y.body and len(x.body) >= 5:
        v = x.compare(y)
        if v is not None:
            return "modal_relation", v
    if (v := predicate_pair(a, b)) is not None:
        return "predicate_pair", v
    left, tail, rev = terminal(a)
    if len(left) >= 5 and tail and tail not in ("있다", "없다") and b == left + rev and not x.mode:
        return "opposite_effect", False
