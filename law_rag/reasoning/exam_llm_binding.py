"""Rebind model-selected evidence to a complete statute frame, without free-text edits."""

import re
from .exam_articles import STATUTES
from .exam_entailment import ground
from .exam_llm import GUARD, VERSION, wording, extract_plan, spans
from .exam_llm_model import SelectionError
from .exam_subsumption import PERSON

# Positive mention of a role is not enough. Consume the whole declaration,
# including its subject. Grant no role by implication or by name alone.
DECLARATION = re.compile(
    rf"({PERSON})[은는이가](?:이사건의?)?(피고인|피의자|검사|변호인|재판장|피고인의법정대리인)(?:이다|입니다)"
)
MARKERS = {
    "피고인": "피고인은",
    "피의자": "피의자는",
    "검사": "검사는",
    "변호인": "변호인은",
    "법원": "법원은",
    "재판장": "재판장은",
    "피고인의법정대리인": "피고인의법정대리인은",
}
READING = re.compile(
    rf"피고인({PERSON})[은는이가]공판조서[를을](?:읽지못한다|읽을수없다|읽지못했다)"
)
INDIGENT = re.compile(
    rf"피고인({PERSON})[은는이가](?:빈곤|경제적어려움)(?:으로|때문에)변호인을선임(?:하지못해|할수없어|할수없어서)(?:법원에)?국선변호인(?:의)?선정을(?:청구|신청)(?:했다|하였다)"
)
CONSENT = re.compile(
    rf"피고인({PERSON})[은는이가](?:자신의)?법정대리인({PERSON})의상소취하에동의(?:했다|하였다)"
)
END = {"허용": "할수있다", "의무": "해야한다", "금지": "할수없다", "의무없음": "할의무가없다"}
BLOCK = re.compile(
    r"[.。①-⑳!?？“”‘’<>]|다만|오직|반드시|항상|무조건|에한해|불구하고|원칙적으로|경우에도|위[①-⑤]|뿐만아니라"
)


def _slot(plan, body, passage, key):
    item = plan["pointers"].get(key)
    if not item:
        return ""
    start, end = item["span"]
    return wording((body if item["source"] == "claim" else passage)[start:end])


def _bind_facts(fact, actor, action, topic):
    """Return canonical components only for attested facts, never a truth label."""
    if not fact:
        return actor, "", action, []
    if m := DECLARATION.fullmatch(fact):
        if actor != m[1]:
            return None
        return m[2], "", action, ["동일인", "소송상 지위"]
    if m := READING.fullmatch(fact):
        if (
            topic != "cpa.55.2"
            or actor != m[1]
            or action not in {"공판조서의낭독을청구", "공판조서낭독을청구"}
        ):
            return None
        return (
            "",
            STATUTES[topic].condition,
            "공판조서의낭독을청구",
            ["동일인", "피고인", "공판조서 독해 불능"],
        )
    if m := INDIGENT.fullmatch(fact):
        if (
            topic != "cpa.33.2"
            or actor != "법원"
            or action not in {"국선변호인을선정", m[1] + "에게국선변호인을선정"}
        ):
            return None
        return (
            actor,
            STATUTES[topic].condition,
            "변호인을선정",
            ["피고인", "빈곤으로 선임 불능", "본인의 선정 청구"],
        )
    if m := CONSENT.fullmatch(fact):
        if topic != "cpa.351.0" or actor != m[2] or m[1] == m[2] or action != "상소를취하":
            return None
        return (
            "피고인의법정대리인",
            STATUTES[topic].condition,
            action,
            ["법정대리인", "본인의 상소 취하 동의"],
        )
    return None


def _join_facts(plan, passage, fact):
    """Join only two independent, fully consumed sentences with the same person."""
    if not passage:
        return ""
    if not fact:
        return None
    if fact == wording(passage):
        return fact
    if len(plan["events"]) != 2:
        return None
    first, second = [wording(passage[i:j]) for i, j in (e["span"] for e in plan["events"])]
    if m := DECLARATION.fullmatch(first):
        if m[2] == "피고인" and re.fullmatch(
            re.escape(m[1]) + r"[은는이가]공판조서를읽(?:지못한다|을수없다)", second
        ):
            return "피고인" + second
    if m := re.fullmatch(
        rf"피고인({PERSON})[은는이가](빈곤|경제적어려움)(?:때문에|으로)변호인을선임(?:할수없다|하지못한다)",
        first,
    ):
        if re.fullmatch(
            re.escape(m[1])
            + r"[은는이가](?:법원에)?국선변호인(?:의)?선정을(?:청구|신청)(?:했다|하였다)",
            second,
        ):
            return f"피고인{m[1]}은{m[2]}으로변호인을선임할수없어국선변호인선정을청구했다"
    return None


def verify(plan, body, passage, year):
    """Reject residual material, even when the language model is certain."""
    key = plan["topic"]
    if type(year) is not int or not 2013 <= year <= 2026:
        return "date_review", None
    if key not in STATUTES:
        return "unbound_norm", None
    if year < STATUTES[key].since:
        return "date_review", None
    if not plan["force"] or not plan["terminal_force"]:
        return "unresolved_force", None
    if plan["force"] != plan["terminal_force"]:
        return "force_conflict", None
    claim = wording(body)
    if BLOCK.search(claim) or GUARD.search(claim):
        return "scope_review", None
    subject, action, ending, fact, condition = (
        _slot(plan, body, passage, k) for k in ("actor", "action", "ending", "fact", "condition")
    )
    if not subject or not action or not ending:
        return "missing_role", None
    if not re.fullmatch(r".+(?:은|는|이|가)", subject):
        return "actor_review", None
    actor = subject[:-1]
    # No material may disappear. A missing negation, exception or second
    # sentence must not silently become the verified rule's premise.
    fact = _join_facts(plan, passage, fact)
    # Boundaries yield prefixes. A leading actor can be inside that prefix
    # ("법원은 직권으로 ...") or follow it ("직권으로 법원은 ...").
    if (
        condition.startswith(subject)
        and plan["pointers"]["actor"]["span"][0] == plan["pointers"]["condition"]["span"][0]
    ):
        reconstructed = condition + action + ending
        condition = condition[len(subject) :]
    else:
        reconstructed = condition + subject + action + ending
    if reconstructed != claim or fact is None:
        return "unconsumed_text", None
    if condition and (passage or condition != STATUTES[key].condition):
        return "condition_review", None
    values = _bind_facts(fact, actor, action, key)
    if not values:
        return "fact_review", None
    role, prereq, effect, checks = values
    if role and role not in MARKERS:
        return "actor_review", None
    # Only exact case-marked arguments and a few explicit synonyms.
    if effect in {"감정에참가", "증인신문에참가"}:
        effect = effect[:-2] + "참여"
    normalized = MARKERS.get(role, "") + (condition or prereq) + effect + END[plan["force"]]
    rows = ground(normalized, year)
    if len(rows) != 1 or rows[0]["topic"] != key:
        return "binding_review", None
    row = rows[0]
    if row["binding"]["actor"] != (MARKERS.get(role) or None):
        return "actor_review", None
    if (row["binding"]["condition"] or "") != (condition or prereq):
        return "condition_review", None
    plan.update(
        resolved_actor=role or "피고인",
        requirements=checks + ["주체·행위 범위 일치", "양태 대조"],
        comparison=row,
    )
    return "verified", row


def eligible(body, passage):
    """Cheap batch filter. Single-claim inspection still supports open extraction."""
    if len(body) > 1500 or len(passage) > 3000:
        return False
    parts, force = spans(body, passage)
    return bool(
        force and parts.get("actor") and parts.get("action") and not BLOCK.search(wording(body))
    )


def assess(body, passage, year, ranker, selector, frame, hits):
    """Optional path. A model cannot replace a conflicting rule or negate an abstention by itself."""
    passage = passage or ""
    try:
        plan = extract_plan(body, passage, year, ranker, selector)
        reason, row = verify(plan, body, passage, year)
    except (SelectionError, TimeoutError, RuntimeError) as exc:
        reason = "model_unavailable"
        if isinstance(exc, SelectionError) and str(exc) in {
            "input_review",
            "too_many_spans",
            "token_limit",
            "nonfinite",
            "invalid_selection",
            "invalid_output",
            "provider_failed",
            "duplicate_field",
            "option_count",
        }:
            reason = str(exc)
        plan = dict(version=VERSION, review_required=True)
        row = None
    frame["llm"] = plan
    plan["reason"] = reason
    if row is None:
        if reason == "force_conflict" and hits:
            frame["hold"] = "llm_conflict"
            return []
        return hits
    if hits:
        if any(h["truth"] != row["matched"] for h in hits):
            plan["reason"] = frame["hold"] = "llm_conflict"
            return []
        plan["reason"] = "agreement"
        return hits
    if frame.get("hold") not in {"no_rule", "case_context"}:
        plan["reason"] = "protected_hold"
        return []
    frame.pop("suggestions", None)
    frame.update(method="llm_binding", comparisons=[row], hold=None)
    if passage:
        frame["case"] = dict(
            version=VERSION,
            truth=row["matched"],
            references=row["references"],
            review_required=True,
            pointers=plan["pointers"],
            requirements=plan["requirements"],
        )
    return [
        dict(
            rule="llm_binding." + row["topic"],
            truth=row["matched"],
            references=row["references"],
            reason=f"원문 대응을 확인한 {row['topic']}의 기준은 ‘{row['expected']}’, 선지의 주장은 ‘{row['claim']}’이다.",
        )
    ]
