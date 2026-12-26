"""Directed textual entailment. A supplied premise is not itself proof of law."""

from dataclasses import dataclass
import re

from .exam_articles import STATUTES
from .exam_knowledge import compare
from .exam_semantic import clean
from .exam_structure import canonical, registry, terminal, MEMBERS

YES, UNKNOWN, NO = "entailment", "neutral", "contradiction"
LABELS = (YES, UNKNOWN, NO)
# An affirmative permission leaves open whether exercise is compulsory.
# A duty presupposes permission in the same capacity and circumstances.
IMPLIES = {"의무": {"허용"}, "금지": {"의무없음"}}
OPPOSITE = {"의무": "의무없음", "의무없음": "의무", "허용": "금지", "금지": "허용"}
ENDINGS = {
    "허용": ("할수있는것이다", "하는것이허용된다"),
    "금지": (
        "하는것이금지된다",
        "하는것은금지된다",
        "하는것은허용되지않는다",
        "해서는안된다",
        "할수없는것이다",
        "하여선안된다",
    ),
    "의무": ("할의무를부담한다", "하는것이의무이다", "할의무가부과된다", "해야만한다"),
    "의무없음": ("하는것이의무는아니다", "할의무를부담하지않는다", "할의무가있지는않다"),
}
SPECIAL = sorted(
    ((end, key) for key, forms in ENDINGS.items() for end in forms), key=lambda v: -len(v[0])
)
LIMIT = re.compile(
    "원칙적으로|예외적으로|특별한사정이없는한|부득이한사정이없는한|경우에만|때에만|오직|한하여|제외|불구하고"
)
ABSOLUTE = re.compile("예외없이|언제나|항상|무조건|어떠한경우에도|반드시")
BLOCK = re.compile(
    r"\d1주일|[@#①-⑳?？.。]|다만|라고가정|라는주장|라면모를|있고,|없고,|해야하고|하여야하며|하지못하고"
)


@dataclass(frozen=True)
class Claim:
    body: str
    force: str
    absolute: bool
    qualified: bool


def parse(text):
    s = clean(text)
    if not s or BLOCK.search(s):
        return None
    for suffix, force in SPECIAL:
        if s.endswith(suffix):
            stem = s[: -len(suffix)]
            break
    else:
        stem, kind, sign = terminal(s)
        if kind not in {"허용", "의무"}:
            return None
        force = kind if sign == "+" else OPPOSITE[kind]
    if len(stem) < 2 or stem.endswith(("다고", "라는말을", "라고", "다고주장")):
        return None
    return Claim(canonical(stem), force, bool(ABSOLUTE.search(stem)), bool(LIMIT.search(stem)))


def relation(left, right):
    if left == right:
        return YES
    if right in IMPLIES.get(left, ()):
        return YES
    if OPPOSITE[left] == right or {left, right} == {"의무", "금지"}:
        return NO
    return UNKNOWN


def signature(claim):
    """Resolve the argument structure without looking up the norm's truth."""
    table, _ = registry()
    return {
        b
        for kind in ("허용", "의무")
        for b in table.get((claim.body, kind), ())
        if b.key in STATUTES
    }


def same_scope(p, h):
    if p.body == h.body:
        return True
    a, b = signature(p), signature(h)
    if len(a) != 1 or len(b) != 1:
        return False
    left, right = next(iter(a)), next(iter(b))
    if left.key != right.key:
        return False
    return left.actor == right.actor or (
        not left.member
        and right.member
        and right.actor in MEMBERS.get(left.actor, ())
        and p.force == ("금지" if STATUTES[left.key].mode == "불허" else STATUTES[left.key].mode)
    )


# Formal statements about a condition. No open-world negation or conversion
# of a one-way implication to an equivalence. Atoms are positive named events.
ATOM = r"([가-힣A-Z0-9]{1,32})"
TYPE = re.compile(
    ATOM + r"[은는이가]\s+" + ATOM + r"의\s*(필요충분|필요|충분)\s*조건(이다|이\s*아니다)"
)
IF = re.compile(ATOM + r"[이가](있|없)으면" + ATOM + r"[이가](있|없)다")
ONLY = re.compile(ATOM + r"[이가]있어야만?" + ATOM + r"[이가]있다")


def implications(text):
    s = clean(text)
    denied = False
    # Preserve the particle boundary, e.g. 허가는 / 개인의. Stripping spaces
    # first can silently move 이/가 inside a noun from one atom to the other.
    if m := TYPE.fullmatch(text.strip().rstrip("。.").strip()):
        denied = clean(m[4]) == "이아니다"
        a, b = m[1], m[2]
        directions = {"필요": [(b, a)], "충분": [(a, b)], "필요충분": [(a, b), (b, a)]}[m[3]]
        edges = [((x, True), (y, True)) for x, y in directions]
    elif m := IF.fullmatch(s):
        a, b = m[1], m[3]
        edges = [((a, m[2] == "있"), (b, m[4] == "있"))]
    elif m := ONLY.fullmatch(s):
        a, b = m[1], m[2]
        edges = [((b, True), (a, True))]
    else:
        return None
    if a == b or any(
        re.search("또는|그리고|아니|않|경우|다만|있으면|없으면|한하여", x) for x in (a, b)
    ):
        return None
    return denied, set(edges) | {((y, not v), (x, not u)) for (x, u), (y, v) in edges}


def symbolic(premise, hypothesis):
    if not all(isinstance(v, str) and clean(v) for v in (premise, hypothesis)):
        raise ValueError("two non-empty statements required")
    a, b = implications(premise), implications(hypothesis)
    if a or b:
        if a and b:
            neg_a, edges_a = a
            neg_b, edges_b = b
            # Denying an equivalence does not identify which direction fails.
            if not neg_a and edges_b <= edges_a:
                return (NO if neg_b else YES), "implication"
            if neg_a and edges_a <= edges_b:
                return (YES if neg_b else NO), "implication"
        return UNKNOWN, "direction_or_condition"
    p, h = parse(premise), parse(hypothesis)
    if not p or not h:
        return UNKNOWN, "unsupported_or_compound"
    if (h.absolute and not p.absolute) or (p.qualified and not h.qualified):
        return UNKNOWN, "overgeneralization"
    if not same_scope(p, h):
        return UNKNOWN, "scope_mismatch"
    label = relation(p.force, h.force)
    return label, "modality_gap" if label == UNKNOWN else "same_scope"


def adjudicate(label, scores=None):
    if label not in LABELS:
        raise ValueError("bad rule label")
    if label == UNKNOWN:
        return UNKNOWN, "insufficient_evidence"
    if scores is None:
        return label, "rules"
    if scores.get("hold"):
        return UNKNOWN, "model_unavailable"
    if scores["label"] != label:
        return UNKNOWN, "model_disagrees"
    return label, "agreement"


def judge(premise, hypothesis, model=None):
    rule, reason = symbolic(premise, hypothesis)
    scores = model.predict([(premise, hypothesis)])[0] if model is not None else None
    label, basis = adjudicate(rule, scores)
    return dict(
        relation=label, rule=rule, reason=reason, model=scores, basis=basis, review_required=True
    )


def statement(key):
    rule = STATUTES[key]
    tail = {"의무": "하여야 한다.", "허용": "할 수 있다.", "불허": "할 수 없다."}[rule.mode]
    return " ".join(x for x in (rule.actor, rule.condition, rule.action + tail) if x)


def ground(text, year):
    """Fallback restricted to a whole, uniquely bound statute and known year."""
    h = parse(text)
    if not h or h.absolute or not year:
        return []
    candidates = signature(h)
    if len(candidates) != 1:
        return []
    binding = next(iter(candidates))
    key = binding.key
    provision = STATUTES[key]
    rule, why = symbolic(statement(key), text)
    if rule == UNKNOWN:
        return []
    claim = "불허" if h.force == "금지" else h.force
    row = compare(key, claim, year)
    if row["date_hold"]:
        return []
    row.update(
        alignment="entailment",
        matched=rule == YES,
        relation=rule,
        reason_code=why,
        paragraph=provision.paragraph or None,
        binding=dict(
            actor=binding.actor or None,
            condition=binding.condition or None,
            action=binding.action,
            modality=h.force,
            enumerated_member=binding.member,
        ),
    )
    return [row]


def review(text, year, frame, hits, model):
    """Veto only. A retrieved neighbour or a neural score never yields a new answer."""
    rows = frame["comparisons"]
    if not hits and frame.get("hold") == "no_rule" and year:
        for item in frame.get("suggestions", []):
            key = item["topic"]
            if key in STATUTES and STATUTES[key].since <= year <= 2026:
                candidate = judge(statement(key), text, model)
                candidate.update(
                    topic=key,
                    references=[STATUTES[key].article],
                    paragraph=STATUTES[key].paragraph or None,
                )
                return dict(checked=False, reason="retrieval_only", candidate=candidate), []
    if len(rows) != 1 or rows[0]["topic"] not in STATUTES or not hits:
        return dict(checked=False, reason="no_single_statute"), hits
    key = rows[0]["topic"]
    result = judge(statement(key), text, model)
    result.update(checked=True, topic=key)
    expected = YES if rows[0]["matched"] else NO
    if result["relation"] != expected:
        result["veto"] = True
        return result, []
    return result, hits
