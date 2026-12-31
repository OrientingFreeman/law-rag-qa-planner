"""283. Source-bound transfer of identity analysis for pairs of charged events."""

from .cases286_compare import compare
from .rules280_sources import Passage, witness
from .meaning_norm import proof
from .exam_live import digest

COMMON = "55e28f3ad08cf4f31a6fa53b970f1772baa4ecce0b9075aabbc71882d3cf9308"
# Each determination requires a dated statute, the general standard, and
# at least one independently witnessed application or distinguishing authority.
STANDARD = Passage(
    "p199750",
    COMMON,
    "공소사실의동일성",
    (
        "사회적사실관계가기본적인점에서동일",
        "피고인의행위와그사회적인사실관계",
        "규범적요소도아울러고려",
    ),
    "social_and_normative",
)
BRIBE = Passage(
    "p199750",
    COMMON,
    "뇌물수수",
    (
        "당초의공소사실(사기)과예비적공소사실(뇌물수수)",
        "피해법익이다르고",
        "기본적인사실관계가동일하다고보기어려",
    ),
    "distinct_transfers",
)
DRUG = Passage(
    "p165620",
    "bc3745b583f9b16bfcb9732b7f9f1fdf1dad784f7d05319c606a6ace7b10e4cb",
    "필로폰",
    ("예비적으로추가된사기의범죄사실", "피해법익이다르고", "기본적인사실관계가동일하다고볼수없다"),
    "different_conduct",
)
CLINIC = Passage(
    "p167504",
    "4a7f57e345e643f4b77b9e271b2ecd0dc0c7eefcc8f9c5fb9a3f07c8e1b5eeb2",
    "의사면허증",
    (
        "의사면허증을대여해준행위",
        "비의료인의의료기관개설행위",
        "단일한범의",
        "피해법익도유사",
        "기본적사실관계가동일한것",
    ),
    "single_course",
)
SEPARATE = Passage(
    "p105681",
    "ec553b07df37463168671e5229931d4733a737e40add6e2262da0e1db060dbe7",
    "공소사실의동일성",
    ("두개의공소사실이양립할수있는것", "공소사실의동일성이인정된다고할수없"),
    "coexisting_transactions",
)
SINGLE = Passage(
    "p116971",
    "c95aa4a5eeeb40861434b293daa0c54c049189480e30f678cf7d9dd1d16cad0d",
    "목적물",
    ("범행의목적물도동일하여서로양립할수없는관계", "법적인평가만", "기본적사실관계가동일하다고"),
    "same_appropriation",
)


def source(book, spec):
    doc = book.tl.docs.get(spec.key)
    if doc and doc["ref"] not in book.tl.held:
        return witness(spec, doc, book.day)


def grounds(pair):
    a, b = pair.before, pair.after
    # An actor or date match alone does not establish a shared transaction.
    if pair.mode == "replace" and (a.action, b.action) == ("lend_license", "joint_open"):
        if (
            a.other == b.other
            and a.target == b.target
            and a.purpose == b.purpose
            and pair.timing == "shared_start"
        ):
            return True, "same_operator_site_start_and_nominee_practice", (CLINIC,)
    if pair.mode != "alternative":
        return
    if (
        (a.action, b.action) == ("overbill", "accept")
        and a.other == b.other
        and a.target != b.target
        and "times" in pair.changed
    ):
        return False, "fee_deception_vs_reward_for_office", (BRIBE,)
    if (
        (a.action, b.action) == ("deliver", "deceive")
        and b.object == "drug_price"
        and a.other == b.other
        and a.facts.times[0] == b.facts.times[-1]
        and b.facts.times[0] < b.facts.times[-1]
    ):
        return False, "drug_delivery_vs_distinct_price_fraud", (DRUG,)
    if (
        (a.action, b.action) == ("encumber", "deceive")
        and b.object == "price"
        and a.target == b.target
        and a.other != b.other
        and pair.timing == "same_window"
    ):
        # Distinguish competing legal descriptions of a single taking. Here the
        # initial receipt and later security grant to a third party can coexist.
        return False, "independent_price_receipt_and_third_party_security", (SEPARATE, SINGLE)


def identity(book, q):
    if q.goal != "공소장변경이 허용된다" or q.hold or q.topic or q.context or q.day != book.day:
        return [], dict(stop="scope")
    pair = compare(q.text)
    if not pair:
        return [], dict(stop="roles")
    for fact in (pair.before.facts, pair.after.facts):
        if any(f"{t.year:04}-{t.month:02}-{t.day:02}" > q.day for t in fact.times):
            return [], dict(stop="future_event")
    info = pair.trace()
    finding = grounds(pair)
    if not finding:
        return [], dict(info, stop="distinction")
    allowed, reason, applications = finding
    traces = [source(book, x) for x in (STANDARD, *applications)]
    law = book.law("298.1", "공소사실의동일성을해하지않는한도에서허가해야한다")
    if not law or not all(traces):
        return [], dict(info, stop="authority")
    steps = [
        dict(
            input=[(info["pair"], True), (reason, True)],
            output=("basic_identity", allowed),
            sources=list(map(digest, traces)),
        ),
        dict(
            input=[("basic_identity", allowed)],
            output=("amendment", allowed),
            sources=[digest(law)],
        ),
    ]
    path = proof(
        q.text,
        "charge_comparison",
        allowed,
        [*traces, law],
        steps=steps,
        comparison=info,
        request=q.key,
        basis="analogy" if SINGLE in applications else "case_transfer",
    )
    return [path], dict(info, stop="proved", ground=reason)
