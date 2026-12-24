"""Check one proposed use of one item or severable portion against one accused."""

from __future__ import annotations

from dataclasses import dataclass, fields
from datetime import date

from .evidence_review import EDITION, EFFECTIVE, Check, EvidenceScreen
from .legal_schema import FactStatus

CHECKED = "2026-12-24"
CONSENT, IMPEACH, SIMPLE = "318", "318-2", "318-3"
PLAYBACK = "rule-134-5"
REVERSAL = "2012도13665"
COUNSEL, WITHDRAW, APPEAL = "99도2029", "2004도4428", "89도2366"
PERSON, PART, ABSENCE = "84도1552", "90도1303", "91도865"
LIMIT, NOTICE, DENIAL, DEFENSE = "2011도5459", "2005도2617", "2013도12507", "94도1159"


def _validate(obj, categories, skip=()):
    for field in fields(obj):
        key = field.name
        if key in skip:
            continue
        value = getattr(obj, key)
        if key in categories:
            if not isinstance(value, str) or value not in categories[key]:
                raise ValueError(key)
        elif value is not None and type(value) is not bool:
            raise ValueError(key)


@dataclass(frozen=True)
class Consent:
    mode: str = "unknown"
    scope: str = "unknown"
    withdrawal: str = "unknown"
    prosecutor_agrees: bool | None = None
    authentic: bool | None = None
    communicated_to_court: bool | None = None
    no_conflict: bool | None = None
    accused_absent: bool | None = None
    absence_permitted: bool | None = None
    unrepresented_at_hearing: bool | None = None
    simplified_order: bool | None = None
    covered_by_special_rule: bool | None = None
    no_objection: bool | None = None

    def __post_init__(self):
        _validate(
            self,
            {
                "mode": {
                    "direct",
                    "counsel",
                    "other_accused",
                    "implied",
                    "absence",
                    "simplified",
                    "none",
                    "unknown",
                },
                "scope": {"whole", "separate_part", "outside", "ambiguous", "unknown"},
                "withdrawal": {"none", "before_completion", "after_completion", "unknown"},
            },
        )
        for mode, keys in [
            ("counsel", ("no_conflict",)),
            ("absence", ("accused_absent", "absence_permitted", "unrepresented_at_hearing")),
            ("simplified", ("simplified_order", "covered_by_special_rule", "no_objection")),
        ]:
            if self.mode != mode and any(getattr(self, k) is not None for k in keys):
                raise ValueError(f"unexpected {mode} facts")
        if self.mode == "simplified" and self.prosecutor_agrees is not None:
            raise ValueError("use no_objection for all parties in simplified proceedings")
        if self.mode in {"absence", "simplified"} and (
            self.withdrawal not in {"unknown", "none"} or self.communicated_to_court is not None
        ):
            raise ValueError("review express consent separately from deemed consent")


@dataclass(frozen=True)
class Use:
    as_of: str | None = None
    purpose: str = "unknown"
    material: str = "unknown"
    record_issue: str = "general"
    lawful: bool | None = None
    voluntary: bool | None = None
    consent: Consent | None = None
    # Impeachment and memory refresh must never silently become proof.
    used_for_facts: bool | None = None
    at_hearing: bool | None = None
    hearsay_defect_only: bool | None = None
    portions_identified: bool | None = None
    opportunity_to_respond: bool | None = None
    examined: bool | None = None
    memory_unclear: bool | None = None
    refresh_needed: bool | None = None
    prosecutor_requested: bool | None = None
    original_speaker_only: bool | None = None

    def __post_init__(self):
        if self.as_of is not None and (
            not isinstance(self.as_of, str) or date.fromisoformat(self.as_of).isoformat() != self.as_of
        ):
            raise ValueError("as_of must be YYYY-MM-DD")
        _validate(
            self,
            {
                "record_issue": {"general", "police_denial", "post_testimony_reversal"},
                "purpose": {"proof", "impeachment", "refresh", "unknown"},
                "material": {"document", "object", "oral", "interview_video", "unknown"},
            },
            ("as_of", "consent"),
        )
        if self.material != "document" and self.record_issue != "general":
            raise ValueError("record_issue requires a document")
        if isinstance(self.consent, dict):
            object.__setattr__(self, "consent", Consent(**self.consent))
        if self.consent is not None and not isinstance(self.consent, Consent):
            raise ValueError("consent must be an object")
        if self.material == "object" and self.voluntary is not None:
            raise ValueError("object means a non-statement exhibit")
        if self.purpose == "proof" and self.used_for_facts is False:
            raise ValueError("conflicting purpose")


@dataclass(frozen=True)
class Review(EvidenceScreen):
    material: str
    record_issue: str
    consent_mode: str | None
    scope: str | None
    withdrawal: str | None

    knowledge_id = "kr.criminal.agreement"
    title = "증거동의와 탄핵증거의 사용 범위 검토"
    statutes = {
        **{
            n: (f"{EDITION} 제{title}", f"https://www.law.go.kr/법령/형사소송법/제{title}")
            for n, title in (
                (CONSENT, "318조"),
                (IMPEACH, "318조의2"),
                (SIMPLE, "318조의3"),
                ("308-2", "308조의2"),
                ("317", "317조"),
            )
        },
        PLAYBACK: ("형사소송규칙 제134조의5", "https://www.law.go.kr/법령/형사소송규칙/제134조의5"),
    }
    precedents = {
        COUNSEL: "변호인의 동의와 피고인의 명시적 반대·즉시 이의",
        WITHDRAW: "증거조사 완료 전후의 동의 철회",
        APPEAL: "항소심에서의 범행 부인",
        PERSON: "공동피고인별 동의 및 불분명한 부동의 범위",
        PART: "분리 가능한 현장상황 기재",
        ABSENCE: "재판 거부 후 피고인과 변호인이 함께 무단퇴정한 사안",
        LIMIT: "탄핵자료로 범죄사실이나 간접사실을 인정하는 사용 제한",
        NOTICE: "탄핵 부분 특정, 사전 방어 기회와 법정 조사",
        REVERSAL: "공판 증언 후 검사가 유리한 증언을 일방적으로 번복시켜 작성한 조서",
        DENIAL: "내용을 부인한 경찰 피의자신문조서와 임의성",
        DEFENSE: "유죄 입증과 공소사실에 반하는 자료의 구별",
    }


def _consent(c, ask, refs, notes):
    refs.append(CONSENT)
    if c.mode == "unknown":
        ask("mode", "누가 어떤 방식으로 증거 사용에 동의했는가?", None, CONSENT)
        return "needs_facts"
    if c.mode == "other_accused":
        refs.append(PERSON)
        notes.append("다른 공동피고인의 동의를 현재 피고인에게 확장하지 않는다.")
        return "outside_consent"
    if c.mode == "none":
        notes.append("제311조 이하의 독립된 증거능력 근거가 있는지 별도로 검토한다.")
        return "outside_consent"
    if c.mode == "implied":
        notes.append(
            "이견이 없다는 말만으로 동의를 추정하지 않는다. 고지와 진술의 전체 맥락을 검토한다."
        )
        return "intent_review"
    if c.mode == "absence":
        ask("absent", "대상 피고인이 실제로 출정하지 않았는가?", c.accused_absent, CONSENT)
        ask(
            "permitted",
            "피고인의 출정 없이 증거조사할 법적 요건을 충족했는가?",
            c.absence_permitted,
            CONSENT,
        )
        ask(
            "unrepresented",
            "대리인과 변호인 모두 출정하지 않았는가?",
            c.unrepresented_at_hearing,
            CONSENT,
        )
        refs.append(ABSENCE)
        notes.append("무단퇴정과 퇴정명령을 구별한다. 불출석 사실만으로 동의를 간주하지 않는다.")
    elif c.mode == "simplified":
        refs.append(SIMPLE)
        ask("order", "제286조의2의 간이공판절차 결정이 있는가?", c.simplified_order, SIMPLE)
        ask(
            "covered",
            "제310조의2, 제312~314조 또는 제316조에 해당하는 증거인가?",
            c.covered_by_special_rule,
            SIMPLE,
        )
        ask("unopposed", "검사·피고인·변호인 모두 증거 사용에 이의가 없는가?", c.no_objection, SIMPLE)
    else:
        ask("court", "증거 사용에 대한 동의가 법원에 표시되었는가?", c.communicated_to_court, CONSENT)
        if c.mode == "counsel":
            ask("authority", "피고인의 명시적 반대와 즉시 이의가 모두 없는가?", c.no_conflict, COUNSEL)
        if c.withdrawal == "unknown":
            ask("withdrawal", "철회가 있었는가? 해당 증거조사가 끝나기 전인가?", None, WITHDRAW)
        elif c.withdrawal == "before_completion":
            refs.append(WITHDRAW)
            return "withdrawn"
        elif c.withdrawal == "after_completion":
            refs.extend((WITHDRAW, APPEAL))
            notes.append(
                "조사 완료 뒤의 번복이나 항소심에서의 범행 부인만으로 종전 동의가 사라지지 않는다."
            )
    if c.mode != "simplified":
        ask("prosecution", "검사도 해당 자료의 증거 사용에 동의했는가?", c.prosecutor_agrees, CONSENT)
    if c.scope == "outside":
        refs.append(PERSON)
        return "outside_consent"
    if c.scope in {"unknown", "ambiguous"}:
        ask(
            "scope",
            "동의 범위에 이 자료 또는 분리 가능한 해당 부분이 명확히 포함되는가?",
            None,
            PERSON,
        )
    if c.scope == "separate_part":
        refs.append(PART)
        notes.append("분리하여 동의한 부분에 한해 검토한다.")
    ask("authentic", "법원이 해당 서류나 물건을 진정한 것으로 인정했는가?", c.authentic, CONSENT)
    return "consent_candidate"


def assess(use: Use) -> Review:
    checks, refs, notes = [], [], []
    c = use.consent or Consent()

    def ask(key, question, value, ref):
        status = (
            FactStatus.MISSING
            if value is None
            else FactStatus.SATISFIED if value else FactStatus.UNSATISFIED
        )
        checks.append(Check(key, question, status, ref))
        refs.append(ref)

    def finish(route):
        if route.endswith("_candidate"):
            if any(x.status == FactStatus.UNSATISFIED for x in checks):
                route = "route_not_met"
            elif any(x.status == FactStatus.MISSING for x in checks):
                route = "needs_facts"
        return Review(
            use.as_of,
            use.purpose,
            route,
            tuple(checks),
            tuple(dict.fromkeys(refs)),
            tuple(notes),
            use.material,
            use.record_issue,
            c.mode if use.consent else None,
            c.scope if use.consent else None,
            c.withdrawal if use.consent else None,
        )

    if not use.as_of or not EFFECTIVE <= use.as_of <= CHECKED:
        notes.append("기준일의 법령과 판례를 먼저 확인한다.")
        return finish("date_review")
    if use.purpose == "unknown":
        ask(
            "purpose",
            "사실 인정, 진술의 증명력 다툼, 기억 환기 중 실제 목적은 무엇인가?",
            None,
            IMPEACH,
        )
    if use.material == "unknown":
        ask("material", "서류·물건·진술·수사기관 진술 영상녹화물 중 무엇인가?", None, CONSENT)
    if checks:
        return finish("needs_facts")
    ask(
        "lawful",
        "수집 절차의 적법성과 독립된 사용 금지 사유가 없음을 확인했는가?",
        use.lawful,
        "308-2",
    )
    if use.material != "object":
        ask("voluntary", "해당 진술의 임의성이 확인되었는가?", use.voluntary, "317")
    if any(x.status == FactStatus.UNSATISFIED for x in checks):
        notes.append("위법수집 또는 임의성 문제는 동의나 사용 목적 변경으로 해소하지 않는다.")
        return finish("exclusion_review")
    if use.record_issue == "post_testimony_reversal":
        refs.append(REVERSAL)
        notes.append(
            "재소환 경위와 일방적인 증언 번복 여부를 확인한다. 전문법칙만의 문제로 처리하지 않는다."
        )
        return finish("record_procedure_review")
    if use.purpose != "proof":
        ask(
            "limited",
            "범죄사실과 간접사실의 인정에 모두 사용하지 않는가?",
            None if use.used_for_facts is None else not use.used_for_facts,
            LIMIT,
        )
        if use.used_for_facts:
            notes.append("사실 인정에 쓰려는 부분은 별도의 본증 요건을 검토한다.")
            return finish("proof_use_review")
    if use.material == "interview_video" and use.purpose != "refresh":
        refs.append(IMPEACH)
        notes.append(
            "수사기관의 진술 영상녹화물은 여기서 본증·탄핵 후보로 처리하지 않는다. 특별법과 다른 용도는 별도 검토한다."
        )
        return finish("video_review")
    if use.purpose == "proof":
        if use.material == "oral":
            refs.append(CONSENT)
            return finish("outside_consent")
        if use.material == "object" and (c.mode == "simplified" or c.scope == "separate_part"):
            refs.append(SIMPLE if c.mode == "simplified" else PART)
            return finish("scope_review")
        return finish(_consent(c, ask, refs, notes))
    if use.purpose == "refresh":
        if use.material != "interview_video":
            refs.append(IMPEACH)
            return finish("outside_playback")
        ask("hearing", "원진술자가 공판준비 또는 공판기일에 진술하는 중인가?", use.at_hearing, IMPEACH)
        ask("memory", "기억이 명백하지 않은 사항이 특정됐는가?", use.memory_unclear, IMPEACH)
        ask("necessary", "기억을 환기할 필요가 인정되는가?", use.refresh_needed, IMPEACH)
        ask("request", "검사가 재생을 신청했는가?", use.prosecutor_requested, PLAYBACK)
        ask("viewer", "기억 환기가 필요한 원진술자만 시청하는가?", use.original_speaker_only, PLAYBACK)
        notes.append("기억 환기를 위한 재생 절차만 검토한다. 재생 후 봉인·반환 절차를 확인한다.")
        return finish("refresh_candidate")
    if use.material == "object":
        refs.append(IMPEACH)
        return finish("outside_impeachment_rule")
    if use.record_issue == "police_denial":
        refs.append(DENIAL)
    ask("hearing", "탄핵 대상은 공판준비 또는 공판기일의 진술인가?", use.at_hearing, IMPEACH)
    ask(
        "defect",
        "제312~316조에 따른 제한만 문제 되는 서류 또는 진술인가?",
        use.hearsay_defect_only,
        IMPEACH,
    )
    ask(
        "parts",
        "어떤 자료의 어느 부분으로 대상 진술의 어느 부분을 다투는지 특정했는가?",
        use.portions_identified,
        NOTICE,
    )
    ask("response", "상대방에게 사전에 공격·방어 기회를 주었는가?", use.opportunity_to_respond, NOTICE)
    ask("examined", "법정에서 탄핵 목적의 실질적 증거조사가 있었는가?", use.examined, NOTICE)
    notes.append(
        "증명력을 다투는 목적에 한정한다. 증거목록 기재나 형식적인 명칭만으로 조사 여부를 결정하지 않는다."
    )
    return finish("impeachment_candidate")
