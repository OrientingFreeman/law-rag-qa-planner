"""Review a single use of a statement. Never return a verdict or an answer key."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from datetime import date

from .hearsay_documents import DOCUMENT_CASES, Document, review_document
from .legal_schema import (
    SCHEMA_VERSION,
    ExternalReference,
    FactStatus,
    LegalReasoningSchema,
    NodeType,
    ReasoningNode,
    ReasoningRelation,
    SourceProvenance,
)

EDITION = "형사소송법 제22009호"
EFFECTIVE = "2026-10-02"
CHECKED = "2026-12-23"
ARTICLES = "https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq="
SOURCES = {
    "310-2": "https://www.law.go.kr/lsLinkCommonInfo.do?gt=&lsJoLnkSeq=1008707329",
    **{str(i): ARTICLES + "1034039221" for i in range(311, 317)},
    "318": ARTICLES + "1034038921",
}
CASES = {
    **DOCUMENT_CASES,
    "2020도17109": "진술의 존재와 내용의 진실성, 간접 사용",
    "2010도5948": "전문진술 기재 조서와 재전문진술의 구별",
    "2008도6985": "참고인의 법정 부인과 조사자의 증언",
    "2009도6788": "정당한 증언거부권 행사",
    "2018도13945": "증언거부 상황의 원인과 특별한 사정",
    "2015도17115": "해외 체류와 출석 확보 노력",
}
BASE = ("310-2", "2020도17109")
PURPOSES = {"truth", "utterance", "circumstance", "unknown"}
FORMS = {
    "document",
    "oral",
    "police_record",
    "record_of_oral",
    "private_document",
    "document_314",
    "repeated_oral",
    "record_of_repeated_oral",
    "other",
    "unknown",
}
ROLES = {"accused", "other", "unknown"}
AVAILABILITY = {"unavailable", "available", "denied_in_court", "refused", "abroad_only", "unknown"}


@dataclass(frozen=True)
class StatementUse:
    # Input is a reviewed fact pattern. None means not established either way.
    as_of: str | None = None
    purpose: str = "unknown"
    reused_for_truth: bool | None = None
    form: str = "unknown"
    original: str = "unknown"
    reliable: bool | None = None
    availability: str = "unknown"
    exceptional_refusal: bool | None = None
    lawful: bool | None = None
    contents_accepted: bool | None = None
    accurate: bool | None = None
    cross_opportunity: bool | None = None
    # Outer layer in a police record of a non-defendant's hearsay testimony.
    record_reliable: bool | None = None
    consent: bool | None = None
    document: Document | None = None

    def __post_init__(self):
        if self.as_of is not None:
            if (
                not isinstance(self.as_of, str)
                or date.fromisoformat(self.as_of).isoformat() != self.as_of
            ):
                raise ValueError("as_of must be YYYY-MM-DD")
        if isinstance(self.document, dict):
            object.__setattr__(self, "document", Document(**self.document))
        if self.form == "document":
            if not isinstance(self.document, Document):
                raise ValueError("form=document requires a document object")
        elif self.document is not None:
            raise ValueError("document requires form=document")
        categories = dict(purpose=PURPOSES, form=FORMS, original=ROLES, availability=AVAILABILITY)
        for f in fields(self):
            value = getattr(self, f.name)
            if f.name in categories:
                if not isinstance(value, str) or value not in categories[f.name]:
                    raise ValueError(f.name)
            elif f.name not in {"as_of", "document"} and value is not None and type(value) is not bool:
                raise ValueError(f.name)


@dataclass(frozen=True)
class Check:
    key: str
    question: str
    status: FactStatus
    basis: str


@dataclass(frozen=True)
class Screen:
    as_of: str | None
    classification: str
    route: str
    checks: tuple[Check, ...]
    references: tuple[str, ...]
    notes: tuple[str, ...]
    provision: str | None = None

    def to_dict(self):
        return {
            **asdict(self),
            "edition": None if self.route == "date_review" else EDITION,
            "review_required": True,
            "admissibility": None,
            "follow_up": [c.question for c in self.checks if c.status == FactStatus.MISSING],
        }

    def graph(self) -> LegalReasoningSchema:
        """Attach rule, fact and follow-up nodes to the existing review schema."""
        nodes, edges = [], []
        for ref in self.references:
            statute = ref in SOURCES
            title = f"대법원 {ref}"
            if statute:
                number = "310조의2" if ref == "310-2" else ref + "조"
                title = f"{EDITION} 제{number}"
            uri = SOURCES[ref] if statute else "https://www.law.go.kr/precInfoP.do?evtNo=" + ref
            key = "authority." + ref.replace("도", "do")
            kind = "statute" if statute else "precedent"
            link = (ExternalReference(ref, kind, title),)
            nodes.append(
                ReasoningNode(
                    key,
                    NodeType.LEGAL_BASIS,
                    title,
                    CASES.get(ref, ""),
                    provenance=(SourceProvenance(key, kind, title, uri=uri),),
                    statute_references=link if statute else (),
                    case_references=() if statute else link,
                )
            )
        if self.references:
            # A route can require review even when no individual condition is evaluated.
            nodes.append(ReasoningNode("scope", NodeType.ELEMENT, "검토 대상", self.route))
            for ref in self.references:
                suffix = ref.replace("도", "do")
                edges.append(
                    ReasoningRelation("scope." + suffix, "scope", "governed_by", "authority." + suffix)
                )
        for check in self.checks:
            rule, fact, ask = (s + "." + check.key for s in ("rule", "fact", "ask"))
            nodes.extend(
                [
                    ReasoningNode(rule, NodeType.ELEMENT, check.key),
                    ReasoningNode(
                        fact, NodeType.FACT_REQUIREMENT, check.question, fact_status=check.status
                    ),
                ]
            )
            edges.extend(
                [
                    ReasoningRelation("requires." + check.key, rule, "requires_fact", fact),
                    ReasoningRelation(
                        "basis." + check.key, rule, "governed_by", "authority." + check.basis
                    ),
                ]
            )
            if check.status == FactStatus.MISSING:
                nodes.append(
                    ReasoningNode(
                        ask,
                        NodeType.FOLLOW_UP_QUESTION,
                        check.question,
                        question_template=check.question,
                    )
                )
                edges.append(ReasoningRelation("clarify." + check.key, fact, "clarified_by", ask))
        schema = LegalReasoningSchema(
            SCHEMA_VERSION,
            "kr.criminal.hearsay",
            "criminal_procedure",
            "전문법칙 검토",
            tuple(nodes),
            tuple(edges),
            self.to_dict(),
        )
        schema.validate()
        return schema


def assess(use: StatementUse) -> Screen:
    """Check only the specified route. A failed condition never excludes other routes."""
    checks, refs, notes = [], list(BASE), []
    classification = "unresolved"
    provision = None

    def add(name, question, value, article):
        status = (
            FactStatus.MISSING
            if value is None
            else FactStatus.SATISFIED if value else FactStatus.UNSATISFIED
        )
        checks.append(Check(name, question, status, article))
        refs.append(article)

    def result(route, note):
        return Screen(
            use.as_of,
            classification,
            route,
            tuple(checks),
            tuple(dict.fromkeys(refs)),
            tuple(notes + [note]),
            provision,
        )

    if not use.as_of or not EFFECTIVE <= use.as_of <= CHECKED:
        refs.clear()
        return result("date_review", "기준일 또는 해당 시점의 법령과 경과규정을 확인하세요.")
    if use.purpose != "truth" and use.reused_for_truth is not True:
        if use.purpose == "unknown":
            add("purpose", "이 진술로 무엇을 증명하려 하나요?", None, "310-2")
            return result("needs_facts", "사용 목적을 특정하세요.")
        add(
            "independent",
            "최종 추론도 진술 내용의 진실성과 무관한가요?",
            True if use.reused_for_truth is False else None,
            "310-2",
        )
        if use.reused_for_truth is None:
            return result("needs_facts", "간접적으로 진실성을 입증하는지 확인하세요.")
        classification = "non_hearsay"
        return result("outside_rule", "이 사용 목적에서만 전문법칙 적용 밖입니다.")
    classification = "hearsay"
    add("truth_use", "최종적으로 원진술 내용의 진실성에 의존하나요?", True, "310-2")
    if use.reused_for_truth:
        notes.append("최종 추론에서 진술 내용의 진실성에 의존합니다.")
    if use.consent is not False:
        refs.append("318")
        notes.append("증거동의의 범위와 진정성은 별도 심사합니다.")
        if use.consent:
            return result("consent_review", "동의만으로 증거능력을 확정할 수 없습니다.")
    if use.document is not None:
        review = review_document(
            use.document,
            original=use.original,
            reliable=use.reliable,
            cross_opportunity=use.cross_opportunity,
        )
        provision = review.provision
        refs.extend(review.references)
        if review.note:
            notes.append(review.note)
        for name, question, value in review.requirements:
            add(name, question, value, review.references[0])
        return _finish(checks, result)
    if use.form in {"repeated_oral", "record_of_repeated_oral"}:
        refs.extend(("316", "2010도5948"))
        return result("nested_review", "재전문진술에는 단순 전문진술의 예외를 반복 적용하지 않습니다.")
    if use.form == "document_314":
        # Precondition: the reviewer identified an eligible 312/313 document.
        refs.extend(("312", "313", "314"))
        unavailable = {"available": False, "denied_in_court": False, "unavailable": True}.get(
            use.availability
        )
        if use.availability == "abroad_only":
            refs.append("2015도17115")
            notes.append("해외 체류만 확인됐습니다. 출석 확보 노력과 불가능 사유를 확인하세요.")
        if use.availability == "refused":
            refs.extend(("2009도6788", "2018도13945"))
            if use.exceptional_refusal is False:
                unavailable = False
            else:
                notes.append("거부 경위와 피고인의 관여 등 특별한 사정을 검토하세요.")
        add("unavailable", "법정에서 진술할 수 없는 법정 사유가 입증됐나요?", unavailable, "314")
        add("reliable", "진술 또는 작성 당시의 특신상태가 증명됐나요?", use.reliable, "314")
        return _finish(checks, result)
    if use.form in {"other", "unknown", "private_document"}:
        refs.extend(
            ("313", "314")
            if use.form == "private_document"
            else ("311", "312", "313", "314", "315", "316")
        )
        return result("form_review", "작성 주체와 자료 유형별 별도 요건을 확인하세요.")
    if use.original == "unknown":
        add("speaker", "원진술자는 해당 피고인인가요, 다른 사람인가요?", None, "310-2")
        return result("needs_facts", "원진술자를 먼저 특정하세요.")

    if use.form in {"police_record", "record_of_oral"}:
        if use.form == "police_record" and use.original == "accused":
            notes.append("제312조 제3항 검토")
        else:
            notes.append("제312조 제4항 검토")
        add("lawful", "사법경찰관의 조서 작성 절차와 방식이 적법한가요?", use.lawful, "312")
        if use.form == "police_record" and use.original == "accused":
            add(
                "content",
                "공판준비 또는 공판기일에 피고인 또는 변호인이 내용을 인정했나요?",
                use.contents_accepted,
                "312",
            )
        else:
            add(
                "accuracy",
                "진술과 조서 기재의 동일성이 법정 방식으로 증명됐나요?",
                use.accurate,
                "312",
            )
            add(
                "cross",
                "피고인 측이 원진술자를 실제로 신문할 기회가 있었나요?",
                use.cross_opportunity,
                "312",
            )
            add(
                "record_reliable",
                "조서에 기록된 진술 당시 특신상태가 증명됐나요?",
                use.record_reliable,
                "312",
            )
            refs.append("314")
            notes.append("조서 자체는 제312조 제4항으로 심사합니다. 제314조 예외는 별도 검토하세요.")

    if use.form in {"oral", "record_of_oral"}:
        notes.append("제316조 제1항 검토" if use.original == "accused" else "제316조 제2항 검토")
        if use.form == "record_of_oral":
            refs.append("2010도5948")
            notes.append("조서 자체와 그 안에 포함된 전문진술을 각각 심사합니다.")
        if use.original == "other":
            unavailable = {"available": False, "denied_in_court": False, "unavailable": True}.get(
                use.availability
            )
            if use.availability == "denied_in_court":
                refs.append("2008도6985")
            if use.availability == "abroad_only":
                notes.append("해외 체류만으로 진술 불능을 추정하지 않습니다.")
            add("unavailable", "제316조 제2항의 원진술자 진술 불능이 증명됐나요?", unavailable, "316")
        add("reliable", "전달 대상인 원진술 당시의 특신상태가 증명됐나요?", use.reliable, "316")
    return _finish(checks, result)


def _finish(checks, result):
    if any(c.status == FactStatus.UNSATISFIED for c in checks):
        return result("not_met", "선택한 예외 경로에 충족되지 않은 요건이 있습니다.")
    if any(c.status == FactStatus.MISSING for c in checks):
        return result("needs_facts", "누락된 요건을 추가로 확인하세요.")
    return result("candidate", "검토한 요건만 충족합니다. 위법수집·임의성 등은 별도 심사하세요.")
