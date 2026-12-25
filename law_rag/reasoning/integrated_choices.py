"""Read-only, multi-issue triage of the entire criminal procedure export."""

from __future__ import annotations

import re
from collections import Counter
from datetime import date

from . import (
    agreement_choices,
    confession_choices,
    custody_choices,
    interview_choices,
    investigation_choices,
    judgment_choices as result,
    trial_choices as court,
    court_choices as bench,
    procedure_choices as procedural,
    principles_choices as basics,
    appeal_choices as remedy,
    special_choices as exceptional,
    prosecution_choices as proc,
    exclusion_choices,
    hearsay_choices,
    search_seizure_choices,
)
from .residual_choices import supplement
from .evidence_choices import SegmentationReview, _key, _units, compare_labels
from .evidence_review import CHECKED, EFFECTIVE

SCHEMA = "law_rag.legal_choices_review.v1"
SUBJECT = "형사소송법"
# Existing topic rules include weak cues such as "exception" and "consent".
# Require a separate, local anchor before applying them outside their own topic.
# Review the procedural history before the evidence and its proposed use.
MODULES = {
    "principle": ("principle", basics.principle, basics.CHECKED, basics.principle.anchor),
    "process": ("process", procedural.process, proc.CHECKED, procedural.process.anchor),
    "decision": ("decision", procedural.decision, proc.CHECKED, procedural.decision.anchor),
    "court": ("court", bench.court, proc.CHECKED, bench.court.anchor),
    "judge": ("judge", bench.judge, proc.CHECKED, bench.judge.anchor),
    "actor": ("actor", bench.actor, proc.CHECKED, bench.actor.anchor),
    "accused": ("accused", bench.accused, proc.CHECKED, bench.accused.anchor),
    "codef": ("codef", bench.codef, proc.CHECKED, bench.codef.anchor),
    "complaint": ("complaint", proc.complaint, proc.CHECKED, proc.complaint.anchor),
    "investigation": (
        "invest",
        investigation_choices,
        investigation_choices.rules.CHECKED,
        investigation_choices.ANCHOR,
    ),
    "custody": ("arrest", custody_choices, custody_choices.rules.CHECKED, custody_choices.ANCHOR),
    "search": (
        "search",
        search_seizure_choices,
        search_seizure_choices.rules.CHECKED,
        r"압수|수색영장|제21[5-9]조|피압수자|임의(?:로)?제출|유류물|가환부|압수장물",
    ),
    "interview": (
        "silence",
        interview_choices,
        interview_choices.rules.CHECKED,
        interview_choices.ANCHOR,
    ),
    "silence": ("silence", basics.silence, basics.CHECKED, basics.silence.anchor),
    "petition": ("petition", proc.petition, proc.CHECKED, proc.petition.anchor),
    "charge": ("charge", proc.charge, proc.CHECKED, proc.charge.anchor),
    "change": ("change", proc.change, proc.CHECKED, proc.change.anchor),
    "prepare": ("prepare", court.prepare, proc.CHECKED, court.prepare.anchor),
    "lawyer": ("lawyer", court.lawyer, proc.CHECKED, court.lawyer.anchor),
    "trial": ("trial", court.trial, proc.CHECKED, court.trial.anchor),
    "simple": ("simple", court.simple, proc.CHECKED, court.simple.anchor),
    "evidence": ("evidence", court.evidence, proc.CHECKED, court.evidence.anchor),
    "witness": ("witness", court.witness, proc.CHECKED, court.witness.anchor),
    "limit": ("limit", result.limit, proc.CHECKED, result.limit.anchor),
    "final": ("final", result.final, proc.CHECKED, result.final.anchor),
    "dismiss": ("dismiss", result.dismiss, proc.CHECKED, result.dismiss.anchor),
    "appeal": ("appeal", remedy.appeal, proc.CHECKED, remedy.appeal.anchor),
    "worse": ("worse", remedy.worse, proc.CHECKED, remedy.worse.anchor),
    "period": ("period", remedy.period, proc.CHECKED, remedy.period.anchor),
    "retrial": ("retrial", exceptional.retrial, proc.CHECKED, exceptional.retrial.anchor),
    "special": ("special", exceptional.special, proc.CHECKED, exceptional.special.anchor),
    "exclusion": (
        "illegal",
        exclusion_choices,
        CHECKED,
        r"위법수집|제308조의2|독수독과|(?:2|이)차적?증거|통신비밀보호법|타인간의대화|(?:위법|불법|영장없|강제채혈).{0,40}증거(?:능력|로)|증거능력.{0,20}위법",
    ),
    "confession": (
        "confession",
        confession_choices,
        confession_choices.rules.CHECKED,
        r"자백|보강(?:증거|법칙)|진술.{0,9}임의성|제309조|제310조(?!의2)|제317조",
    ),
    "hearsay": (
        "hearsay",
        hearsay_choices,
        CHECKED,
        r"전문(?:법칙|증거|진술)|제31(?:0조의2|[1-6]조)|특신상태|특히신빙할수있는상태|피의자신문조서|구속적부심문조서|진술조서|진술기재서류|당연히증거능력|(?:진술서|공판조서|감정서).{0,18}증거능력",
    ),
    "agreement": (
        "agreement",
        agreement_choices,
        agreement_choices.rules.CHECKED,
        r"증거동의|제318조|탄핵증거|기억.{0,3}환기|증거로.{0,12}(?:동의|부동의)|증거로함에",
    ),
    "proof": ("proof", basics.proof, basics.CHECKED, basics.proof.anchor),
}
PILOTS = {"search": "search_seizure", **{k: k for k in MODULES if k != "search"}}
# Bare nouns such as "압수" or "자백" in a question on another topic
# do not justify assigning a substantive rule. Keep only specific residual cues.
EXPLICIT = {
    "investigation": [],
    "custody": [],
    "interview": [],
    "search": [
        (
            r"압수.{0,4}영장|수색영장|제215조",
            "warrant_scope",
            "215",
            "영장의 범위와 집행 방법을 확인했는가?",
        )
    ],
    "exclusion": [
        (
            r"위법수집|위법.{0,40}증거능력|제308조의2",
            "collection",
            "308-2",
            "수집 하자와 증거 취득 사이의 관계는 무엇인가?",
        )
    ],
    "confession": [
        (
            r"진술거부권.{0,32}자백|자백.{0,32}진술거부권",
            "voluntariness",
            "309",
            "고지 절차와 별도로 자백의 임의성을 확인했는가?",
        ),
        (
            r"보강(?:법칙|증거)|제310조(?!의2)",
            "support",
            "310",
            "본인의 자백 외에 독립적인 보강 자료가 있는가?",
        ),
        (r"제309조|자백.{0,10}임의성", "voluntariness", "309", "자백의 임의성에 의문이 있는가?"),
        (r"제317조|진술.{0,9}임의성", "statement", "317", "진술의 임의성을 확인했는가?"),
    ],
    "hearsay": [
        (r"전문법칙|전문증거|제310조의2", "truth", "310-2", "원진술 내용의 진실성에 의존하는가?")
    ],
    "agreement": [
        (r"탄핵증거|제318조의2", "impeachment", "318-2", "증명력을 다투는 사용에 그치는가?"),
        (
            r"증거동의|증거로.{0,12}동의|제318조(?!의)",
            "consent",
            "318",
            "증거 사용에 대한 동의의 범위는 어디까지인가?",
        ),
    ],
}


def suggest(text, stem, topic, when, *, passage=""):
    body = re.sub(r"\s+", "", text)
    candidates = {}
    refs = {}
    for name, (primary, module, checked, pattern) in MODULES.items():
        direct = primary == topic
        anchor = re.search(pattern, body)
        # Paired dates are choices for an arrest-review calculation in the stem.
        timed_choice = name == "period" and topic == "bail" and re.match(r"^\d{4}\.", body)
        if not direct and not anchor and not timed_choice:
            continue
        # Outside the dedicated topic a routine police warning is already covered.
        if (
            name == "silence"
            and not direct
            and "warning" in candidates.get("interview", {}).get("issues", ())
            and not re.search(
                r"헌법|자기부죄|불이익|양형|강요|묵비|진술강제|거짓진술|고지받을권리", body
            )
        ):
            continue
        hint = module.suggest(text, stem)
        if not hint["issues"] and not hint.get("document_candidates"):
            if not anchor or (name == "search" and re.search(r"서명|날인|환부", body)):
                continue
            hits = [
                (issue, ref, q)
                for pattern, issue, ref, q in EXPLICIT.get(name, ())
                if re.search(pattern, body)
            ]
            if not hits:
                continue
            hint = dict(
                issues=[h[0] for h in hits],
                questions=[h[2] for h in hits],
                reference_candidates=[h[1] for h in hits],
                cautions=[],
            )
        for ref in hint.pop("reference_candidates"):
            refs.setdefault(ref, []).append(name)
        hint.pop("review_required", None)
        candidates[name] = dict(
            trigger="topic" if direct else "unit",
            date_review=not when or not EFFECTIVE <= when <= checked,
            **hint,
        )
    # Supplemental prompts never supersede a specialist or assert legal validity.
    if not candidates:
        hint = supplement.suggest(text, passage)
        if hint["issues"]:
            for ref in hint.pop("reference_candidates"):
                refs[ref] = ["supplement"]
            hint.pop("review_required")
            candidates["supplement"] = dict(
                trigger="context" if hint["cautions"] else "unit", date_review=True, **hint
            )
    return dict(
        order=list(candidates),
        modules=candidates,
        reference_modules=refs,
        date_review=any(c["date_review"] for c in candidates.values()) if candidates else None,
    )


def _sum_units(q):
    # Some years put the list in a boxed extra field. Never label the numeric answers.
    passage = (q.get("passage") or "").strip()
    extra = (q.get("extra") or "").strip()
    box = re.fullmatch(r"\[\[상자:\s*보\s*기\]\](.*?)\[\[/상자\]\]", extra, re.S)
    if (passage and extra) or (not passage and not box):
        raise SegmentationReview("ambiguous period sources")
    lines = [s.strip() for s in (passage or box[1]).splitlines() if s.strip()]
    rows = [re.fullmatch(r"([○◯]|[ㄱ-ㅎ]\.)\s+(.+)", line) for line in lines]
    if len(rows) < 2 or not all(rows) or any(not re.search(r"\(\s*\)", m[2]) for m in rows):
        raise SegmentationReview("incomplete period clauses")
    marks = [m[1] for m in rows]
    if not (
        all(m in ("○", "◯") for m in marks)
        or marks == [k + "." for k in "ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ"[: len(rows)]]
    ):
        raise SegmentationReview("ambiguous period marks")
    return [
        (q["question_id"] + f":derived:sum-{n}", m[2], "passage") for n, m in enumerate(rows, 1)
    ]


def _review_units(q):
    # In count questions the numbered options encode totals, not legal assertions.
    units = list(_units(q))
    if re.search(r"숫자(?:를모두합|의합)", re.sub(r"\s+", "", q["stem"])) and all(
        re.fullmatch(r"\d+", body.strip()) for _, body, _ in units
    ):
        return _sum_units(q)
    if not re.search(r"몇\s*개|개수", q["stem"]) or not all(
        re.fullmatch(r"\d+\s*개", body.strip()) for _, body, _ in units
    ):
        return units
    parts = [line.strip() for line in q.get("passage", "").splitlines() if line.strip()]
    if len(parts) < 2 or not all(re.fullmatch(r"[○◯]\s+\S.*", line) for line in parts):
        raise SegmentationReview("ambiguous count question")
    return [
        (q["question_id"] + f":derived:count-{i}", part[1:].strip(), "passage")
        for i, part in enumerate(parts, 1)
    ]


def _join(questions, concepts):
    primary = {}
    for c in concepts:
        if c["schema"] != "legal_choices.concept.v1" or c["version"] != "lc-topic-1":
            raise ValueError("unsupported concept export")
        if type(c["primary"]) is not bool or type(c["ready"]) is not bool:
            raise ValueError("invalid concept flags")
        if not c["primary"] or c["subject"] != SUBJECT:
            continue
        k = _key(c)
        if k in primary or not isinstance(c["concept_id"], str) or not c["concept_id"].strip():
            raise ValueError("duplicate or invalid primary concept")
        primary[k] = c
    if len({k[0] for k in primary}) != 1:
        raise ValueError("expected a single release with criminal procedure questions")
    ready = {}
    for q in questions:
        if q["schema"] != "legal_choices.retrieval.v1":
            raise ValueError("unsupported retrieval export")
        if q["paper"]["subject"] != SUBJECT:
            continue
        k = _key(q)
        if (
            k in ready
            or k not in primary
            or not primary[k]["ready"]
            or primary[k]["paper_id"] != q["paper"]["id"]
        ):
            raise ValueError("duplicate, unrequested or inconsistent question")
        if type(q["paper"]["year"]) is not int or not isinstance(q["stem"], str):
            raise ValueError("invalid paper year or stem")
        when = q["as_of"]
        if when is not None and (
            not isinstance(when, str) or date.fromisoformat(when).isoformat() != when
        ):
            raise ValueError("invalid as_of")
        ready[k] = q
    if set(ready) != {k for k, c in primary.items() if c["ready"]}:
        raise ValueError("missing ready questions")
    return primary, ready


def audit(questions, concepts):
    primary, ready = _join(questions, concepts)
    rows = []
    unit_ids = set()
    held = []
    for k, c in sorted(primary.items()):
        base = dict(
            schema=SCHEMA,
            release=k[0],
            question_id=k[1],
            concept_id=c["concept_id"],
            review_required=True,
            admissibility=None,
        )
        if k not in ready:
            held.append(dict(**base, reason="source_review"))
            continue
        q = ready[k]
        try:
            units = _review_units(q)
        except SegmentationReview:
            held.append(dict(**base, reason="segmentation_review"))
            continue
        for uid, body, origin in units:
            if uid in unit_ids:
                raise ValueError("duplicate unit ID")
            unit_ids.add(uid)
            rows.append(
                dict(
                    **base,
                    unit_id=uid,
                    origin=origin,
                    year=q["paper"]["year"],
                    as_of=q["as_of"],
                    **suggest(
                        body, q["stem"], c["concept_id"], q["as_of"], passage=q.get("passage") or ""
                    ),
                )
            )
    matched = [r for r in rows if r["order"]]
    multi = [r for r in matched if len(r["order"]) > 1]
    unmatched = {r["question_id"]: r["concept_id"] for r in rows if not r["order"]}
    for r in matched:
        unmatched.pop(r["question_id"], None)

    def count(items):
        return len({r["question_id"] for r in items})

    return dict(
        schema=SCHEMA,
        release=next(iter(primary))[0],
        questions=len(primary),
        ready=len(ready),
        analyzed=count(rows),
        held=held,
        units=len(rows),
        derived=sum(r["origin"] == "passage" for r in rows),
        questions_with_candidates=count(matched),
        units_with_candidates=len(matched),
        specialist_units=sum("supplement" not in r["modules"] for r in matched),
        shared_reference_units=sum(
            any(len(v) > 1 for v in r["reference_modules"].values()) for r in multi
        ),
        candidates_without_reference=sum(not r["reference_modules"] for r in matched),
        supplemental_issues=dict(
            Counter(
                issue
                for r in matched
                for issue in r["modules"].get("supplement", {}).get("issues", [])
            )
        ),
        multi_questions=count(multi),
        multi_units=len(multi),
        candidate_units_requiring_date_review=sum(r["date_review"] for r in matched),
        module_units=dict(Counter(key for r in rows for key in r["order"])),
        combinations=dict(Counter("+".join(r["order"]) for r in multi)),
        cross_topic_only=sum(
            all(m["trigger"] == "unit" for m in r["modules"].values()) for r in matched
        ),
        uncovered_by_topic=dict(Counter(unmatched.values())),
        uncovered_units_by_topic=dict(Counter(r["concept_id"] for r in rows if not r["order"])),
        rows=rows,
    )


def compare_pilots(report, pilots):
    """Measure retention of the provisional in-topic labels, not full-bank precision."""
    results = {}
    for name, (topic, module, _, _) in MODULES.items():
        subset = [
            dict(
                release=r["release"],
                unit_id=r["unit_id"],
                issues=r["modules"].get(name, {}).get("issues", []),
            )
            for r in report["rows"]
            if r["concept_id"] == topic
        ]
        results[name] = compare_labels({"rows": subset}, pilots[name], module.ISSUES)
    return results
