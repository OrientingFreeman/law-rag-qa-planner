"""Shared criminal evidence checklist and review-only graph."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import ClassVar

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


def immediate_article(key):
    title = key.replace("-", "조의") if "-" in key else key + "조"
    return (
        "즉결심판에 관한 절차법 제" + title,
        "https://www.law.go.kr/LSW/lsInfoP.do?ancYnChk=0&chrClsCd=010202&efYd=20261002&lsiSeq=290641",
    )


def _suffix(ref):
    return ref.replace("도", "do").replace("모", "mo").replace("오", "o")


@dataclass(frozen=True)
class Check:
    key: str
    question: str
    status: FactStatus
    basis: str


@dataclass(frozen=True)
class EvidenceScreen:
    knowledge_id: ClassVar[str]
    title: ClassVar[str]
    statutes: ClassVar[dict[str, tuple[str, str]]]
    precedents: ClassVar[dict[str, str]]

    as_of: str | None
    classification: str
    route: str
    checks: tuple[Check, ...]
    references: tuple[str, ...]
    notes: tuple[str, ...]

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
            statute = ref in self.statutes
            if statute:
                title, uri = self.statutes[ref]
            else:
                title = f"대법원 {ref}"
                uri = "https://www.law.go.kr/precInfoP.do?evtNo=" + ref
            key = "authority." + _suffix(ref)
            kind = "statute" if statute else "precedent"
            link = (ExternalReference(ref, kind, title),)
            nodes.append(
                ReasoningNode(
                    key,
                    NodeType.LEGAL_BASIS,
                    title,
                    self.precedents.get(ref, ""),
                    provenance=(SourceProvenance(key, kind, title, uri=uri),),
                    statute_references=link if statute else (),
                    case_references=() if statute else link,
                )
            )
        if self.references:
            # A route can require review even when no individual condition is evaluated.
            nodes.append(ReasoningNode("scope", NodeType.ELEMENT, "검토 대상", self.route))
            for ref in self.references:
                suffix = _suffix(ref)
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
                        "basis." + check.key,
                        rule,
                        "governed_by",
                        "authority." + _suffix(check.basis),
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
            self.knowledge_id,
            "criminal_procedure",
            self.title,
            tuple(nodes),
            tuple(edges),
            self.to_dict(),
        )
        schema.validate()
        return schema
