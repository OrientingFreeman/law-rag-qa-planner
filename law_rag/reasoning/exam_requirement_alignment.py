"""One-way, evidence-bound alignment of examination claims. Retrieval proposes only."""

from dataclasses import asdict
import re

from .exam_authorities import compact, structure, compare_registry
from .exam_evidence_frames import holding_rule, normalize, provision_rule, statutory
from .exam_entailment import YES, NO, UNKNOWN
from .exam_sources import source_url

VERSION = "kr.criminal.requirements.28"
SLOTS = ("actor", "condition", "exception", "action", "force", "quantities", "procedure")
PROCEDURE = re.compile(
    "공소제기|정식재판청구|약식명령|제1심|항소심|상고심|공판정|서면|구술|청구|선고|판결|송달|고지"
)
JOIN = re.compile(
    r"(?<=할수있)고,|(?<=할수없)고,|(?<=해야)하고,|(?<=하여야)하고,|(?<=다)[.。](?:그리고|또한)?"
)


def fields(text):
    s = normalize(text)
    # The existing boundary parser expects the full topic particle.
    # Restore it for field detection only, never in the proof comparator.
    row = structure(re.sub(r"(때|경우)에(?!는|도|만|서)", r"\1에는", s))
    row["procedure"] = PROCEDURE.findall(s)
    if m := re.search(r"(?:다만|단,).+", s):
        row["exception"] = m[0]
    return row


def compare_fields(premise, claim):
    """A slot mismatch is diagnostic. Only a separately proven rule can decide."""
    a, b = fields(premise), fields(claim)
    result = {}
    for slot in SLOTS:
        x, y = a[slot], b[slot]
        if not x and not y:
            continue
        change = "same" if x == y else "missing" if not y else "added" if not x else "different"
        result[slot] = dict(premise=x, claim=y, change=change)
    return result


def usable(bank, u):
    if not bank.year or not 2013 <= bank.year <= 2026 or u.case:
        return False
    if u.status in {"new", "duplicate"}:
        return True
    if u.status != "edition_review" or compare_registry(u.key, {"text": u.text}) not in {
        "new",
        "duplicate",
    }:
        return False
    # A historical difference outside the year is permitted only when an
    # earlier snapshot AND the selected snapshot attest the complete same row.
    return u.key in bank.corroborated


def evidence(u):
    return dict(
        id=u.key, reference=u.ref, source=u.source, date=u.day, url=source_url(u.source, u.day)
    )


def step(u, claim, proof, extra=()):
    return dict(
        **asdict(proof),
        sources=[evidence(x) for x in (u, *extra)],
        requirements=compare_fields(u.text, claim),
    )


def prove_one(bank, claim, ranked):
    proofs = []
    for u in ranked:
        if u.case:
            proof = holding_rule(u, claim)
            if proof:
                proofs.append(step(u, claim, proof))
            continue
        if not usable(bank, u) or u.items:
            continue
        extra = {}
        if u.key == "cpa.250.0":
            table = bank.units.get("cpa.249.1")
            if table and usable(bank, table):
                extra[table.key] = table
        proof, links = provision_rule(u, claim, extra)
        if not proof:
            proof = statutory(u.text, claim)
        if proof:
            proofs.append(step(u, claim, proof, links))
    # Multiple judicial formulations can corroborate a finding. Never
    # resolve disagreement by counting duplicates or picking the top score.
    if len({p["verdict"] for p in proofs}) > 1:
        return "conflict", proofs
    if not proofs or proofs[0]["verdict"] == UNKNOWN:
        return "unresolved", proofs
    return proofs[0]["verdict"], proofs


def paired(bank, first, other):
    """Bind a reference to the previous paragraph only inside the same conjunction."""
    if first["verdict"] != YES or len(first["sources"]) != 1:
        return None
    key = first["sources"][0]["id"]
    m = re.fullmatch(r"cpa\.([0-9-]+)\.([1-9]\d*)", key)
    if not m:
        return None
    u = bank.units.get(f"cpa.{m[1]}.{int(m[2])+1}")
    if not u or u.items or not usable(bank, u):
        return None
    p = normalize(u.text)
    for lead in ("전항의경우에", "제" + m[2] + "항의경우에"):
        if p.startswith(lead) and other.startswith(("이외에", "이경우에")):
            body = re.sub("^(?:이외에|이경우에)", "", other)
            proof = statutory(p[len(lead) :], body)
            if proof and proof.verdict != UNKNOWN:
                return step(u, other, proof, [bank.units[key]])
    return None


def infer(bank, text):
    report = dict(
        version=VERSION, relation=UNKNOWN, reason="unresolved", steps=[], review_required=True
    )
    if not bank.year or not 2013 <= bank.year <= 2026:
        return dict(report, reason="date_review")
    if not 1 <= len(text) <= 1500 or re.search(r"[①-⑳?!？]|\d\s+\d", text):
        return dict(report, reason="input_review")
    claim = compact(text)
    if claim.endswith((".", "。")):
        return dict(report, reason="input_review")
    ranked = [u for u, _ in bank.rank(claim, 8)]
    if not ranked:
        return dict(report, reason="no_evidence")
    report["nearest"] = dict(
        **evidence(ranked[0]), requirements=compare_fields(ranked[0].text, claim)
    )
    result, steps = prove_one(bank, claim, ranked)
    if result == "conflict":
        return dict(report, reason="conflict", steps=steps)
    if result in {YES, NO}:
        return dict(report, relation=result, reason="verified", steps=steps)
    # Do not split arbitrary embedded clauses, negatives or disjunctions.
    edges = list(JOIN.finditer(claim))
    if len(edges) != 1 or re.search("다만|불구하고|경우에만|하거나,|또는,", claim):
        return dict(report, steps=steps)
    edge = edges[0]
    first = claim[: edge.start()] + (
        "하다" if edge[0] == "하고," else "다" if edge[0] == "고," else ""
    )
    second = claim[edge.end() :]
    if not second or not first:
        return report
    a, proofs = prove_one(bank, first, [u for u, _ in bank.rank(first, 8)])
    if a not in {YES, NO}:
        return dict(report, reason="conflict" if a == "conflict" else "partial", steps=proofs)
    extra = paired(bank, proofs[0], second) if len(proofs) == 1 else None
    if extra:
        b, tail = extra["verdict"], [extra]
    else:
        # An independent second sentence needs its own actor; otherwise
        # implicit scope could leak from the first.
        if not fields(second)["actor"] or not fields(first)["actor"] or fields(first)["condition"]:
            return dict(report, reason="partial", steps=proofs)
        b, tail = prove_one(bank, second, [u for u, _ in bank.rank(second, 8)])
    if b not in {YES, NO}:
        return dict(
            report, reason="conflict" if b == "conflict" else "partial", steps=proofs + tail
        )
    return dict(
        report,
        relation=NO if NO in (a, b) else YES,
        operator="all",
        reason="verified",
        steps=proofs + tail,
    )


def review(bank, text, frame, hits, *, context="", allow=True):
    if context.strip() or not allow:
        frame["alignment"] = dict(
            version=VERSION,
            reason="context_review",
            relation=UNKNOWN,
            steps=[],
            review_required=True,
        )
        return hits
    return bind(frame, hits, infer(bank, text))


def bind(frame, hits, result):
    """Apply the same conflict, model and prior-hold checks to every projection."""
    frame["alignment"] = result
    if result["reason"] == "conflict":
        frame["hold"] = "alignment_conflict"
        return []
    if result["relation"] == UNKNOWN:
        return hits
    truth = result["relation"] == YES
    llm = frame.get("llm", {})
    opposed = (
        llm.get("force") and llm.get("terminal_force") and llm["force"] != llm["terminal_force"]
    )
    if (
        opposed
        or llm.get("reason") == "force_conflict"
        or any(h["truth"] is not truth for h in hits)
    ):
        frame["hold"] = result["reason"] = "alignment_conflict"
        result["relation"] = UNKNOWN
        return []
    if hits:
        result["reason"] = "agreement"
        return hits
    if frame.get("hold") != "no_rule" or frame.get("authority", {}).get("reason") in {
        "conflict",
        "ambiguous",
        "protected_hold",
    }:
        result.update(reason="protected_hold", relation=UNKNOWN)
        return []
    sources = {s["id"]: s["reference"] for row in result["steps"] for s in row["sources"]}
    frame.pop("suggestions", None)
    frame.update(method="requirement_alignment", hold=None)
    return [
        dict(
            rule="requirements." + "+".join(sources),
            truth=truth,
            references=list(dict.fromkeys(sources.values())),
            reason="근거별 요건 대조 결과 " + ("함의" if truth else "모순"),
        )
    ]


def trace(result):
    return dict(
        relation=result["relation"],
        reason=result["reason"],
        steps=[
            dict(basis=p["basis"], verdict=p["verdict"], sources=[s["id"] for s in p["sources"]])
            for p in result["steps"]
        ],
    )
