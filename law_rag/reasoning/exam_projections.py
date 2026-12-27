"""Narrow, directional projections of verified sources. Never infer from a missing item."""

import re

from .exam_authorities import split_force
from .exam_entailment import YES, NO, UNKNOWN, relation
from .exam_evidence_frames import Proof, normalize
from .exam_requirement_alignment import usable, step

# No global synonym for parties, exceptions or conjunctions. Keep the full
# condition when moving an explicit topic past a subordinate clause.
TOPIC = r"(?:법원은|검사는|재판장은|변호인은|피고인은|피의자는)"
MOVE = re.compile(rf"^({TOPIC})([^,.]+?(?:때에|경우에))(?!도|만|서)")
LIMIT = re.compile(r"전항|전조|각호|제\d+조|다음각|준용|다만|단,|불구하고|이경우|예외|[.。]")
FORMS = (
    ("사물의변별", "사물변별"),
    ("의사의결정", "의사결정"),
    ("그상태가계속되는기간", "그상태가계속하는기간"),
    ("에관해", "에관하여"),
    ("에대해", "에대하여"),
    ("직권에의하여", "직권으로"),
    ("직권에의해", "직권으로"),
    ("할필요는없다", "할의무가없다"),
    ("할필요가없다", "할의무가없다"),
    ("하지않아도된다", "할의무가없다"),
    ("할수는없다", "할수없다"),
    ("해서는아니된다", "할수없다"),
    ("하지못한다", "할수없다"),
    ("하여야한다", "해야한다"),
    ("할수있으며,이경우", "할수있다.이경우"),
    ("할수있고,이경우", "할수있다.이경우"),
    ("그러하지아니하다", "그러하지않다"),
    ("다만,", "단,"),
)


def render(text):
    s = normalize(text)
    for a, b in FORMS:
        s = s.replace(a, b)
    m = MOVE.match(s)
    if (
        m
        and not re.search(r"법원은|검사는|피고인은|재판장은|,|다만|하거나|하고|이경우", m[2])
        and not re.match(TOPIC, s[m.end() :])
    ):
        s = m[2] + m[1] + s[m.end() :]
    return s


def compare(p, h, basis):
    a, x = split_force(p)
    b, y = split_force(h)
    if a == b and x and y and relation(x, y) != UNKNOWN:
        return Proof(basis, x, y, relation(x, y), a)
    if p == h:
        return Proof(basis, p, h, YES, p)
    return None


def linked(bank, u, key):
    v = bank.units.get(key)
    if v and v.source == u.source and v.day == u.day and not v.items and usable(bank, v):
        return v
    return None


def provision(bank, u, h):
    """Return the rule and any supporting paragraphs consumed by the rule."""
    p = render(u.text)
    if u.items:
        return listed(p, h), ()
    if p.startswith(("전항", "전조", "이경우", "이를", "그경우", "그러나")) or len(p) < 10:
        return None, ()
    # Resolve the title only when the cited decision and its operative verb
    # agree. The complete default AND the entire proviso must survive.
    ref = re.match(r"제(\d+)조의(\d+)의결정이취소된때에", p)
    if ref:
        other = linked(bank, u, f"cpa.{ref[1]}-{ref[2]}.0")
        if (
            other
            and other.title.endswith("의 결정")
            and render(other.text).endswith("결정할수있다")
        ):
            title = render(other.title)
            if title[:-3] in render(other.text):
                expected = re.sub(r"^제\d+조의\d+의결정", title, p)
                if h == expected:
                    return Proof("decision_reference", other.key, title, YES, p), (other,)
        return None, ()
    if ".이경우" in p and p.count(".") == 1:
        left, right = p.split(".이경우")
        if h.startswith(left + ".이경우") and not LIMIT.search(left + right):
            return compare(right, h[len(left + ".이경우") :], "consequence"), ()
        return None, ()
    if ".단," in p:
        # A proviso may itself have an exception. Keep every parent in
        # order and compare only the terminal predicate under identical facts.
        arms, claims = p.split(".단,"), h.split(".단,")
        if (
            len(arms) in (2, 3)
            and len(arms) == len(claims)
            and arms[:-1] == claims[:-1]
            and all(arm and not LIMIT.search(arm) for arm in arms + claims)
        ):
            if p == h:
                return Proof("with_exception", p, h, YES, p), ()
            if re.fullmatch(r"[^,.]+(?:때에|경우에)[^,.]+", arms[-1]):
                proof = compare(arms[-1], claims[-1], "exception_chain")
                if proof:
                    return Proof(proof.basis, proof.expected, proof.asserted, proof.verdict, p), ()
        return None, ()
    if LIMIT.search(p) or LIMIT.search(h):
        return None, ()
    # Follow an explicit, unique antecedent in the preceding paragraph.
    if p.startswith("재판장은출석한피고인에게") and u.key == "cpa.266-8.6":
        v = linked(bank, u, u.key[:-1] + "5")
        if v and (
            m := re.search(
                r"피고인은법원의소환이없는때에도(공판준비기일)에출석할수있다$", render(v.text)
            )
        ):
            return compare(p.replace("출석한", m[1] + "에출석한"), h, "attendance_scope"), (v,)
    if u.key == "cpa.283-2.1" and p.startswith("피고인은진술하지아니하거나"):
        if h == "피고인은피고인신문절차에서" + p[len("피고인은") :]:
            return Proof("exercise_context", p, h, YES, "피고인신문절차"), ()
    # Court appointment on its own motion. Do not equate privately
    # retained counsel with court-appointed counsel elsewhere.
    if p.endswith("법원은직권으로변호인을선정해야한다") and "변호인이없는때에" in p:
        alternative = h.replace(
            "피고인에게변호인이없어도법원이직권으로국선변호인",
            "변호인이없는때에법원은직권으로변호인",
        )
        if alternative != h and alternative.endswith("선정할의무가없다"):
            return compare(p, alternative, "appointment_duty"), ()
    # An explicit "only" limits the object of the disposition. Expanding
    # it to the entire related case changes the scope, not just the wording.
    if u.key == "cpa.286-2.0" and "그공소사실에한하여" in p:
        broader = p.replace("그공소사실에한하여", "그공소사실과관련된사건에한하여")
        if h in {broader, broader.replace("절차에의하여심판", "절차에심판")}:
            return Proof("exclusive_object", "그공소사실", "관련된사건", NO, p), ()
    if "원칙적으로" in h and "원칙적으로" not in p:
        if (
            h.count("원칙적으로") == 1
            and h.replace("원칙적으로", "") == p
            and split_force(p)[1] == "의무"
        ):
            return Proof("qualified_default", p, h, YES, p), ()
        return None, ()
    if p.startswith("피고인과변호인은") and p.endswith("열람하거나복사할수있다"):
        for role in ("피고인은", "변호인은"):
            proof = compare(role + p[len("피고인과변호인은") :], h, "individual_access")
            if proof:
                return proof, ()
    return compare(p, h, "restatement"), ()


def listed(p, h):
    """Bind a closed action phrase to an open list without a converse."""
    parts = re.split(r"(\d+)\.", p)
    if len(parts) < 5 or parts[1::2] != [str(i) for i in range(1, len(parts) // 2 + 1)]:
        return None
    m = re.fullmatch(rf"({TOPIC})([가-힣]+절차에서)다음행위를할수있다\.", parts[0])
    if not m:
        return None
    scope = m[1] + m[2]
    if h.startswith(m[2] + m[1]):
        h = scope + h[len(scope) :]
    if not h.startswith(scope):
        return None
    actions = set()
    for item in parts[2::2]:
        if not item.endswith("행위") or LIMIT.search(item) or "그밖에" in item:
            continue
        body = item[:-2].replace("채부(採否)", "채부").replace("순서및방법", "순서·방법")
        for ending, verb in (("하는", "할"), ("받는", "받을")):
            if body.endswith(ending):
                actions.add(body[: -len(ending)] + verb)
                break
    claim = h[len(scope) :].replace("순서및방법", "순서·방법")
    # Every disjunct must independently be granted under the same scope.
    if claim.endswith("수없다") and claim[:-3] in actions:
        return Proof("listed_power", "허용", "금지", NO, h)
    matched = re.fullmatch(r"(.+?)(?:수도|수)있다", claim)
    if not matched:
        return None
    verbs = re.split(r"수도있고,|수있고,|(?<=하)거나", matched[1])
    verbs = [v[:-1] + "할" if v.endswith("하") else v for v in verbs]
    if 1 <= len(verbs) <= 5 and all(v in actions for v in verbs):
        return Proof("listed_power", "|".join(verbs), claim, YES, scope)
    return None


def continuation(bank, u, h):
    """Two consecutive paragraphs with an explicit back-reference and shared scope."""
    if not u.key.endswith(".1") or not usable(bank, u) or u.items:
        return None
    v = linked(bank, u, u.key[:-1] + "2")
    if not v:
        return None
    p, q = render(u.text), render(v.text)
    if not p.startswith("공무원또는공무원이었던자가") or not p.endswith(
        "승낙없이는증인으로신문할수없다"
    ):
        return None
    if not q.startswith("그소속공무소또는당해감독관공서는") or "경우를제외하고는" not in q:
        return None
    for role in ("공무원", "공무원이었던자"):
        left = p.replace("공무원또는공무원이었던자가", role + ("이" if role == "공무원" else "가"))
        if h in {left.removesuffix("할수없다") + "하지못하고," + q, left[:-1] + "고," + q}:
            return step(u, h, Proof("shared_condition", left, q, YES, role), (v,))
    return None


# Only a reviewed, unchanged question + holding pair can license a projection.
# The scope before the conclusion is mandatory, including every fact and party.
# IDs are court source IDs, not examination references.
HOLDINGS = {
    "p117090.2": (
        "98도2111",
        "d9edd9be8078557c9a782c528b983bdd768afc9c4ffd622a10b827c224b453bd",
        r"피고인과검사쌍방이항소하였으나검사가항소이유서를제출하지(?:아니한|않은)경우(?:에|에는)?,?불이익변경금지의?원칙이",
        "적용된다",
        "적용되지않는다",
        True,
    ),
    "p193122.2": (
        "2017도17628",
        "f6b2d87bf0ec9a2d49eafa59a25c6a0b827e6ad5109b0c9718b826dff199e5c5",
        r"직접증거가아닌간접증거나정황증거도(?:자백의)?보강증거가",
        "될수있다",
        "될수없다",
        True,
    ),
    "p84875.2": (
        "2006모646",
        "70dd4a507bb6151c00593f0bae3fc1a541e7e13e18027e20f172ab01eb1320e7",
        r"검사의체포영장또는구속영장청구에대한지방법원판사의재판[은이]항고(?:나|또는)준항고의대상이",
        "된다",
        "되지않는다",
        False,
    ),
    "p85556.1": (
        "2007도10937",
        "9408a32c7bd9e083aa6af161e4a3ccc6c037ef682d1edc3bf681444d716da1f7",
        r"피고인의자백을내용으로하는,?피고인아닌자의진술[은이](?:피고인의자백의)?보강증거가",
        "될수있다",
        "될수없다",
        False,
    ),
    "p604753.1": (
        "92모21",
        "333ec8ade413f25fb3d58ed8c7e010bb8697406243d104d372664c4fbc92796d",
        r"검사[는가]재판의이유만을다투기위하여상소",
        "할수있다",
        "할수없다",
        False,
    ),
}


def case_projection(u, h):
    from .exam_sources import fingerprint

    if u.status != "precedent_review" or u.key not in HOLDINGS:
        return None
    docket, signature, scope, yes, no, positive = HOLDINGS[u.key]
    if u.ref != docket or fingerprint([u.title, u.text]) != signature:
        return None
    match = re.fullmatch(f"({scope})({yes}|{no})", h)
    if match:
        return Proof(
            "holding_scope",
            yes if positive else no,
            match[2],
            YES if positive == (match[2] == yes) else NO,
            match[1],
        )
    return None


def shared_topic(bank, h):
    """Supply an omitted topic only when BOTH complete predicates have evidence.

    Do not move qualifications across independent paragraphs. A repeated condition
    must occur in both premises and be explicit in the first conjunct.
    """
    edge = re.fullmatch(r"(.+?할수있)(?:고|으며),([^,.]+)", h)
    if not edge or LIMIT.search(h) or re.search("거나|또는|만약|아니면|지만|있고,.*있고,", h):
        return []
    first, second = edge[1] + "다", edge[2]
    m = re.match(rf"((?:[^,.]{{2,75}}(?:때에|경우에))?{TOPIC})", first)
    if not m or re.search(rf"{TOPIC}|(?:때에|경우에)|^그|^이경우|^이를", second):
        return []
    prefix = m[1]
    if re.search(r"때에|경우에|한하여|조건|절차에서|기일에|한정", first[m.end() :]):
        return []
    result = []
    for part in (first, prefix + second):
        anchors = []
        for u, _ in bank.rank(part, 8):
            if not usable(bank, u) or u.items:
                continue
            p = render(u.text)
            if not p.startswith(prefix) or LIMIT.search(p):
                continue
            proof = compare(p, part, "shared_topic")
            if proof:
                anchors.append(step(u, part, proof))
        if len(anchors) != 1:
            return []
        result.extend(anchors)
    return result


def project(bank, text, ranked):
    if not bank.year or not 2013 <= bank.year <= 2026:
        return UNKNOWN, []
    h = render(text)
    steps = []
    for u in ranked:
        if u.case:
            p = case_projection(u, h)
            if p:
                steps.append(step(u, text, p))
        elif usable(bank, u):
            p, extra = provision(bank, u, h)
            if p:
                steps.append(step(u, text, p, extra))
            both = continuation(bank, u, h)
            if both:
                steps.append(both)
    if steps:
        labels = {s["verdict"] for s in steps}
        return (labels.pop() if len(labels) == 1 else "conflict"), steps
    steps = shared_topic(bank, h)
    if not steps:
        return UNKNOWN, []
    return (NO if any(s["verdict"] == NO for s in steps) else YES), steps
