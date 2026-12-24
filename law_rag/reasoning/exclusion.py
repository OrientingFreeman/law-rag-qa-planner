"""Screen one collection event and optionally one alleged derivative for human review."""

from __future__ import annotations

from dataclasses import dataclass, fields
from datetime import date

from .evidence_review import CHECKED, EDITION, EFFECTIVE, Check, EvidenceScreen
from .legal_schema import FactStatus

INVESTIGATION_CHECKED = "2026-12-24"
SEARCH_CHECKED = INVESTIGATION_CHECKED
BASE = "308-2"
GENERAL = "2007도3061"
BURDEN = "2009도10412"
PRIVATE = "2010도12244"
LINK = "2008도11437"
ORDER = "2008도7471"
CONSENT = "2010도2094"
WIRE = ("tcp-14", "tcp-4")
METHODS = {
    "search": "영장 범위·집행 절차나 영장 없는 압수의 요건을 위반했는가?",
    "investigation": "수사 개시·유인·검문 또는 신체에 대한 조치에 위법이 있는가?",
    "arrest": "체포·구금이나 동행 과정에 위법이 있는가?",
    "questioning": "진술거부권 고지나 변호인 참여 등 신문 절차를 위반했는가?",
    "recording": "녹음·청취 과정에 별도의 위법이 있는가?",
    "other": "수집 절차에 위법이 있는가?",
    "unknown": "증거를 어떤 방법으로 수집했는가?",
}


def _validate(obj, categories, skip=()):
    for f in fields(obj):
        value = getattr(obj, f.name)
        if f.name in skip:
            continue
        if f.name in categories:
            if not isinstance(value, str) or value not in categories[f.name]:
                raise ValueError(f.name)
        elif value is not None and type(value) is not bool:
            raise ValueError(f.name)


@dataclass(frozen=True)
class Derivative:
    # A proposed connection, never inferred from temporal order alone.
    later: bool | None = None
    relied_on_primary: bool | None = None
    independently_lawful: bool | None = None
    intervening_events: bool | None = None
    statement: bool | None = None
    voluntary: bool | None = None
    attenuated_or_broken: bool | None = None

    def __post_init__(self):
        _validate(self, {})
        if self.later is False and self.relied_on_primary is True:
            raise ValueError("a prior collection cannot rely on later evidence")
        if self.voluntary is not None and self.statement is not True:
            raise ValueError("voluntary requires a statement")
        if self.attenuated_or_broken is not None and self.relied_on_primary is not True:
            raise ValueError("assess attenuation only after establishing reliance")


@dataclass(frozen=True)
class Collection:
    as_of: str | None = None
    collector: str = "unknown"
    method: str = "unknown"
    violation: bool | None = None
    caused_collection: bool | None = None
    substantial_infringement: bool | None = None
    exclusion_defeats_justice: bool | None = None
    exception_proved: bool | None = None
    privacy_reviewed: bool | None = None
    public_interest_reviewed: bool | None = None
    private_conversation_of_others: bool | None = None
    statutory_authority: bool | None = None
    evidence_consent: bool | None = None
    derivative: Derivative | None = None

    def __post_init__(self):
        if self.as_of is not None and (
            not isinstance(self.as_of, str) or date.fromisoformat(self.as_of).isoformat() != self.as_of
        ):
            raise ValueError("as_of must be YYYY-MM-DD")
        if isinstance(self.derivative, dict):
            object.__setattr__(self, "derivative", Derivative(**self.derivative))
        if self.derivative is not None and not isinstance(self.derivative, Derivative):
            raise ValueError("derivative must be an object")
        _validate(
            self,
            {"collector": {"investigator", "private", "court", "unknown"}, "method": METHODS},
            ("as_of", "derivative"),
        )
        if self.method != "recording" and (
            self.private_conversation_of_others is not None or self.statutory_authority is not None
        ):
            raise ValueError("recording facts require method=recording")
        if self.collector != "private" and (
            self.privacy_reviewed is not None or self.public_interest_reviewed is not None
        ):
            raise ValueError("balancing facts require a private collector")
        if self.collector != "investigator" and any(
            v is not None
            for v in (
                self.substantial_infringement,
                self.exclusion_defeats_justice,
                self.exception_proved,
            )
        ):
            raise ValueError("exception facts require an investigator")


@dataclass(frozen=True)
class ExclusionReview(EvidenceScreen):
    derivative_route: str | None
    method: str

    knowledge_id = "kr.criminal.exclusion"
    title = "위법수집증거 검토"
    statutes = {
        BASE: (
            f"{EDITION} 제308조의2",
            "https://www.law.go.kr/LSW/lsSideInfoP.do?docCls=jo&joBrNo=02&joNo=0308&lsiSeq=290189&urlMode=lsScJoRltInfoR",
        ),
        "tcp-14": (
            "통신비밀보호법 제21989호 제14조",
            "https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1035328205",
        ),
        "tcp-4": (
            "통신비밀보호법 제21989호 제4조",
            "https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1035328195",
        ),
    }
    precedents = {
        GENERAL: "압수물과 절차 위반의 실질적 영향",
        BURDEN: "예외를 뒷받침하는 특별한 사정의 증명책임",
        PRIVATE: "사인이 수집한 자료의 이익형량",
        LINK: "1차 수집 경위와 후속 취득 사이의 인과관계",
        ORDER: "대상물 압수 전 이미 채취한 지문",
        CONSENT: "강제연행 후 음주측정과 증거동의",
    }


def _secondary(d, ask, notes):
    if d is None:
        return None
    ask(
        "secondary.lawful", "두 번째 자료를 얻은 절차 자체는 적법했는가?", d.independently_lawful, LINK
    )
    ask("secondary.later", "문제 된 수집 행위 이후에 두 번째 자료를 처음 얻었는가?", d.later, ORDER)
    if d.independently_lawful is False:
        notes.append("두 번째 자료의 고유한 절차 위반을 별도 수집 사건으로 검토한다.")
        return "new_violation_review"
    if d.later is False:
        notes.append("선행 취득 자료의 수집 절차를 독립적으로 검토한다.")
        return "prior_collection_review"
    ask("secondary.reliance", "첫 자료나 그 단서를 실제로 이용했는가?", d.relied_on_primary, LINK)
    if d.relied_on_primary is False:
        return "independent_source_review"
    if d.relied_on_primary is None:
        return "needs_source_facts"
    ask(
        "secondary.intervening",
        "시간·장소 변화나 별도 조사 등 개입 사정이 있는가?",
        d.intervening_events,
        LINK,
    )
    ask("secondary.statement", "두 번째 자료가 진술인가?", d.statement, LINK)
    if d.statement:
        ask(
            "secondary.voluntary",
            "권리 고지와 진술 경위를 검토할 때 자발적인 진술인가?",
            d.voluntary,
            LINK,
        )
    ask(
        "secondary.attenuation",
        "전체 사정을 종합해 인과관계의 희석·단절을 확인했는가?",
        d.attenuated_or_broken,
        LINK,
    )
    notes.append("시간 경과, 새 영장, 자발적 진술 중 하나만으로 인과관계 단절을 추정하지 않는다.")
    if d.statement and d.voluntary is False:
        return "voluntariness_review"
    if None in (
        d.later,
        d.independently_lawful,
        d.intervening_events,
        d.statement,
        d.attenuated_or_broken,
    ) or (d.statement and d.voluntary is None):
        return "needs_link_facts"
    return "attenuation_review" if d.attenuated_or_broken else "continuing_link_review"


def assess(facts: Collection) -> ExclusionReview:
    checks, refs, notes = [], [], []

    def ask(key, question, value, basis=BASE):
        status = (
            FactStatus.MISSING
            if value is None
            else FactStatus.SATISFIED if value else FactStatus.UNSATISFIED
        )
        checks.append(Check(key, question, status, basis))
        refs.append(basis)

    def finish(route):
        secondary = None
        if route != "date_review":
            secondary = _secondary(facts.derivative, ask, notes)
        return ExclusionReview(
            facts.as_of,
            facts.collector,
            route,
            tuple(checks),
            tuple(dict.fromkeys(refs)),
            tuple(notes),
            secondary,
            facts.method,
        )

    checked = (
        INVESTIGATION_CHECKED
        if facts.collector == "investigator"
        and facts.method in {"search", "arrest", "questioning", "investigation"}
        else CHECKED
    )
    if not facts.as_of or not EFFECTIVE <= facts.as_of <= checked:
        notes.append("기준일과 해당 시점의 법령·부칙·판례를 먼저 확인한다.")
        return finish("date_review")
    refs.append(BASE)
    if facts.evidence_consent:
        refs.append(CONSENT)
        notes.append("증거동의만으로 수집 절차의 하자가 해소됐다고 추정하지 않는다.")
    if facts.collector == "unknown":
        ask("collector", "실제 수집자는 수사기관, 법원, 사인 중 누구인가?", None)
    if facts.method == "recording":
        refs.extend(WIRE)
        ask(
            "others",
            "녹음·청취자가 참여하지 않은 비공개 타인 간 대화인가?",
            facts.private_conversation_of_others,
            "tcp-14",
        )
        if facts.private_conversation_of_others is not False:
            ask(
                "authority",
                "해당 녹음·청취를 허용하는 법적 근거와 절차를 갖췄는가?",
                facts.statutory_authority,
                "tcp-14",
            )
            notes.append("대화 참여자와 공개성, 법정 허용 사유 및 증거사용 금지 범위를 우선 검토한다.")
            if facts.private_conversation_of_others and facts.statutory_authority is False:
                return finish("statutory_bar_review")
            if facts.private_conversation_of_others is None or facts.statutory_authority is None:
                return finish("recording_review")
    if facts.method == "unknown":
        ask("method", METHODS["unknown"], None)
    if facts.collector == "unknown":
        return finish("collector_review")
    if facts.collector == "court":
        notes.append("재판 절차나 영장 발부의 하자와 수사기관의 집행상 하자를 나누어 검토한다.")
        return finish("judicial_review")
    if facts.collector == "private":
        ask(
            "privacy",
            "사생활 보호 필요성과 침해 경위·정도를 검토했는가?",
            facts.privacy_reviewed,
            PRIVATE,
        )
        ask(
            "interest",
            "형사소추의 공익과 해당 자료의 필요성을 검토했는가?",
            facts.public_interest_reviewed,
            PRIVATE,
        )
        notes.append("특별법과 국가기관 개입 여부를 확인하고 두 이익의 형량은 검수자가 수행한다.")
        return finish("balancing_review")
    if facts.method == "unknown":
        return finish("method_review")
    ask("violation", METHODS[facts.method], facts.violation)
    if facts.violation is not True:
        return finish("needs_facts" if facts.violation is None else "no_violation_reported")
    ask("causation", "절차 위반으로 이 자료를 얻었는가?", facts.caused_collection, GENERAL)
    if facts.caused_collection is not True:
        return finish("needs_facts" if facts.caused_collection is None else "causation_review")
    notes.append("규정의 목적, 침해 정도, 위반 경위·회피 가능성, 수사기관의 인식과 의도를 확인한다.")
    ask("substantial", "적법절차의 실질적 내용을 침해했는가?", facts.substantial_infringement, GENERAL)
    ask(
        "justice",
        "배제가 오히려 형사사법 정의 실현의 취지를 해치는가?",
        facts.exclusion_defeats_justice,
        GENERAL,
    )
    ask(
        "proof",
        "검사가 예외를 뒷받침할 구체적이고 특별한 사정을 증명했는가?",
        facts.exception_proved,
        BURDEN,
    )
    if (
        facts.substantial_infringement
        or facts.exclusion_defeats_justice is False
        or facts.exception_proved is False
    ):
        return finish("exclusion_review")
    if any(c.status == FactStatus.MISSING for c in checks):
        return finish("needs_facts")
    return finish("exception_review")
