"""Pre-charge police encounters. Facts describe one person, one phase and one exhibit."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from . import custody
from .custody import _article, _only, _validate
from .evidence_review import EFFECTIVE, Check, EvidenceScreen
from .legal_schema import FactStatus

CHECKED = "2026-12-24"
POLICE = "police-3"
COMMENCEMENT = "investigation-rule-16"
TRIGGERS = {
    "attendance",
    "suspect_record",
    "emergency_arrest",
    "custody_application",
    "specified_warrant_application",
}
URINE = "2018도6219"
OPENING = "police-rule-18"
STOP, IDENTITY, SIX = "2011도13999", "2014도7976", "97도1240"
ESCORT, COUNSEL, FORCE = "2005도6810", "96모18", "2012도13611"
TRAP, DISMISS = "2006도2339", "2006도3464"
BLOOD, CONSENT, STORED = "2011도15258", "2013도1228", "98도968"
SEARCH = {
    "urine_warrant": "warrant",
    "blood_warrant": "warrant",
    "emergency_blood": "crime_scene",
    "stored_blood": "voluntary",
}


@dataclass(frozen=True)
class Opening:
    source: str = "unknown"
    suspicion: bool | None = None
    started: bool | None = None
    recorded: bool | None = None
    trigger: str = "unknown"
    registered_immediately: bool | None = None
    preliminary_safeguards: bool | None = None
    oral: bool | None = None
    documented: bool | None = None

    def __post_init__(self):
        _validate(
            self,
            {
                "trigger": TRIGGERS | {"unknown", "other"},
                "source": {"unknown", "complaint", "accusation", "report", "recognition", "other"},
            },
        )
        if self.trigger in TRIGGERS:
            if self.started is False:
                raise ValueError("statutory trigger conflicts with started=false")
            object.__setattr__(self, "started", True)
        _only(self, self.trigger in TRIGGERS, "registered_immediately")
        _only(self, self.started is False, "preliminary_safeguards")
        _only(self, self.source in {"complaint", "accusation"}, "oral")
        _only(self, self.oral is True, "documented")
        _only(self, self.source == "recognition" and self.started is True, "recorded")


@dataclass(frozen=True)
class Stop:
    grounds: bool | None = None
    identification: bool | None = None
    identity_known: bool | None = None
    explained: bool | None = None
    free_to_decline: bool | None = None
    proportionate: bool | None = None
    belongings: str = "unknown"
    separate_basis: bool | None = None

    def __post_init__(self):
        _validate(self, {"belongings": {"unknown", "none", "weapon", "evidence"}})
        _only(self, self.identification is False, "identity_known")
        _only(self, self.belongings == "evidence", "separate_basis")


@dataclass(frozen=True)
class Escort:
    basis: str = "unknown"
    accepted: bool | None = None
    free_to_leave: bool | None = None
    objective: bool | None = None
    counsel_requested: bool | None = None
    access_allowed: bool | None = None
    relocation_needed: bool | None = None
    destination_explained: bool | None = None
    contact: bool | None = None
    counsel_notice: bool | None = None
    station_seconds: int | None = None

    def __post_init__(self):
        _validate(self, {"basis": {"unknown", "stop", "investigation"}}, {"station_seconds"})
        _only(
            self,
            self.basis == "stop",
            "relocation_needed destination_explained contact counsel_notice station_seconds",
        )
        _only(self, self.counsel_requested is True, "access_allowed")

    @property
    def possible_arrest(self):
        return self.accepted is False or self.free_to_leave is False


@dataclass(frozen=True)
class Questioning:
    # The formal label is descriptive only. Reassess when the person's role changes.
    label: str = "unknown"
    targeted: bool | None = None
    investigative_act: bool | None = None
    voluntary_attendance: bool | None = None
    witness_video: bool | None = None
    video_consent: bool | None = None

    @property
    def suspect(self):
        if self.targeted is False:
            return False
        if self.targeted is True and self.investigative_act is True:
            return True
        return None

    def __post_init__(self):
        _validate(self, {"label": {"unknown", "witness", "suspect", "preliminary"}})
        if self.targeted is False and self.investigative_act:
            raise ValueError("inconsistent investigation targeting")
        _only(self, self.suspect is False, "witness_video")
        _only(self, self.witness_video is True, "video_consent")


@dataclass(frozen=True)
class Entrapment:
    agency_link: bool | None = None
    prior_intent: bool | None = None
    opportunity_only: bool | None = None
    induced_by_scheme: bool | None = None

    def __post_init__(self):
        _validate(self, {})
        if self.induced_by_scheme and (self.prior_intent or self.opportunity_only):
            raise ValueError("conflicting origins of the same criminal intent")


@dataclass(frozen=True)
class Body:
    basis: str = "unknown"
    minimum: bool | None = None
    medical: bool | None = None
    last_resort: bool | None = None
    forced_move: bool | None = None
    transfer_necessary: bool | None = None
    personal_consent: bool | None = None
    capable: bool | None = None
    expert_authorized: bool | None = None
    breath_impossible: bool | None = None
    consent_impossible: bool | None = None
    direct_transfer: bool | None = None
    immediate: bool | None = None
    apparent_traces: bool | None = None
    therapeutic: bool | None = None
    secrecy_reviewed: bool | None = None
    warrant_scope: bool | None = None
    safeguards: bool | None = None
    female: bool | None = None
    adult_woman: bool | None = None
    doctor: bool | None = None
    substantial_reason: bool | None = None

    def __post_init__(self):
        b = self.basis
        _validate(
            self,
            {
                "basis": set(SEARCH)
                | {"unknown", "blood_consent", "blood_permit", "inspection", "body_search"}
            },
        )
        _only(self, b not in {"unknown", "stored_blood"}, "minimum")
        _only(
            self,
            b
            in {"urine_warrant", "blood_warrant", "emergency_blood", "blood_permit", "blood_consent"},
            "medical",
        )
        _only(self, b == "urine_warrant", "last_resort forced_move")
        _only(self, self.forced_move is True, "transfer_necessary")
        _only(self, b == "blood_consent", "personal_consent capable")
        _only(self, b == "blood_permit", "expert_authorized")
        _only(
            self,
            b == "emergency_blood",
            "breath_impossible consent_impossible direct_transfer immediate apparent_traces",
        )
        _only(self, b == "stored_blood", "therapeutic secrecy_reviewed")
        _only(self, b in {"inspection", "body_search"}, "warrant_scope female")
        _only(self, b == "inspection", "safeguards substantial_reason")
        _only(self, self.female is True, "adult_woman")
        _only(self, b == "inspection" and self.female is True, "doctor")


@dataclass(frozen=True)
class Investigation:
    opening: Opening | None = None
    stop: Stop | None = None
    escort: Escort | None = None
    questioning: Questioning | None = None
    entrapment: Entrapment | None = None
    body: Body | None = None

    def __post_init__(self):
        for name, cls in {
            "opening": Opening,
            "stop": Stop,
            "escort": Escort,
            "questioning": Questioning,
            "entrapment": Entrapment,
            "body": Body,
        }.items():
            raw = getattr(self, name)
            if isinstance(raw, dict):
                object.__setattr__(self, name, cls(**raw))
            elif raw is not None and not isinstance(raw, cls):
                raise ValueError(name)
        if self.escort and self.escort.basis == "stop" and self.stop is None:
            object.__setattr__(self, "stop", Stop())
        if (
            self.opening
            and self.opening.started is False
            and self.questioning
            and self.questioning.suspect
        ):
            raise ValueError("conflicting investigation status for this phase")
        if self.escort and self.body and self.body.forced_move:
            raise ValueError("separate voluntary escort from movement during warrant execution")
        if self.questioning and self.body:
            raise ValueError("review a statement and a physical exhibit separately")

    @property
    def possible_arrest(self):
        return bool(
            (self.escort and self.escort.possible_arrest)
            or (self.questioning and self.questioning.voluntary_attendance is False)
        )


@dataclass(frozen=True)
class BoundaryReview(EvidenceScreen):
    risks: tuple[str, ...]
    findings: dict[str, str]

    knowledge_id = "kr.criminal.investigation"
    title = "수사 개시와 강제처분 경계"
    statutes = {
        k: _article(k)
        for k in (
            "34",
            "106",
            "109",
            "237",
            "112",
            "120",
            "124",
            "140",
            "141",
            "173",
            "197",
            "199",
            "200",
            "211",
            "215",
            "216",
            "218",
            "219",
            "221",
            "221-4",
            "244-3",
            "327",
        )
    }
    statutes[COMMENCEMENT] = (
        "수사준칙 제36704호 제16조",
        "https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1033770053",
    )
    statutes[POLICE] = (
        "경찰관 직무집행법 제21304호 제3조",
        "https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1029710119",
    )
    statutes[OPENING] = (
        "경찰수사규칙 제649호 제18조",
        "https://www.law.go.kr/법령/경찰수사규칙/제18조",
    )
    precedents = {
        URINE: "채뇨 영장 집행상 이동과 필요 최소한의 조치",
        STOP: "불심검문 대상과 정지의 한도",
        IDENTITY: "불심검문 시 증표 미제시와 구체적 인식",
        SIX: "동행 시간 제한과 퇴거의 자유",
        ESCORT: "동행의 자발성과 후속 체포",
        COUNSEL: "임의동행 중 변호인 접견",
        FORCE: "강제연행과 후속 증거의 관계",
        custody.STATUS: custody.Procedure.precedents[custody.STATUS],
        TRAP: "유인자의 역할과 범의 유발의 종합 판단",
        DISMISS: "위법한 함정수사에 기한 공소제기",
        BLOOD: "혈액 압수와 사고 직후 응급실 채혈",
        CONSENT: "미성년자의 채혈 동의와 의사능력",
        STORED: "진료용 혈액의 보관자와 임의제출 권한",
    }


def _body(b, ask, refs):
    kind = b.basis
    if kind == "unknown":
        ask("body_basis", "검증·수색·채혈 또는 기존 혈액 압수 중 어느 절차인가?", None, "199")
        return
    if kind == "stored_blood":
        refs.extend(["218", "219"])
        ask("therapeutic", "진료 목적으로 이미 분리된 혈액인가?", b.therapeutic, STORED)
        ask("secrecy", "업무상 비밀과 압수거부권 문제를 확인했는가?", b.secrecy_reviewed, "112")
        return
    ask("minimum", "목적에 필요한 최소한의 범위인가?", b.minimum, "199")
    if kind in {"inspection", "body_search"}:
        refs.append("219")
        ask("warrant", "영장에 의한 검증·수색의 요건과 대상·범위를 지켰는가?", b.warrant_scope, "215")
        ask(
            "female",
            "여성의 신체를 대상으로 하는가?",
            b.female,
            "141" if kind == "inspection" else "124",
            False,
        )
        if kind == "inspection":
            refs.append("140")
            ask(
                "traces",
                "피고인 아닌 사람에게 증거 흔적을 확인할 현저한 사유가 있는가?",
                b.substantial_reason,
                "141",
            )
            ask("safeguards", "연령과 건강 등을 고려해 건강·명예를 보호했는가?", b.safeguards, "141")
            if b.female:
                ask(
                    "participant",
                    "의사 또는 성년 여자가 참여했는가?",
                    custody._either(b.doctor, b.adult_woman),
                    "141",
                )
        elif b.female:
            ask("participant", "성년 여자가 수색에 참여했는가?", b.adult_woman, "124")
        return
    if kind == "urine_warrant":
        refs.extend(["106", "109", "120", "219"])
        ask(
            "last_resort",
            "혐의와 중대성, 증거 필요성, 대안의 부재 및 비례성을 확인했는가?",
            b.last_resort,
            URINE,
        )
        ask("medical", "의료인·시설 및 건강과 인격 보호 조치를 확인했는가?", b.medical, URINE)
        ask("move", "채취 장소로 강제로 이동시켰는가?", b.forced_move, URINE, False)
        if b.forced_move:
            ask(
                "transfer_necessary",
                "임의동행을 기대할 수 없고 영장 집행에 필요한 최소한의 이동이었는가?",
                b.transfer_necessary,
                URINE,
            )
        return
    ask("medical", "의료인이 의료용 기구와 의학적 방법으로 채취했는가?", b.medical, BLOOD)
    if kind == "blood_consent":
        ask("capacity", "채혈의 의미를 이해하고 결정할 의사능력이 있었는가?", b.capable, CONSENT)
        ask("personal", "본인이 자유롭게 채혈에 동의했는가?", b.personal_consent, CONSENT)
    elif kind == "blood_permit":
        refs.append("173")
        ask(
            "permit",
            "법관의 감정처분허가장에 따라 위촉받은 감정인이 범위 내에서 시행했는가?",
            b.expert_authorized,
            "221-4",
        )
    elif kind == "blood_warrant":
        refs.extend(["106", "120", "219"])
    elif kind == "emergency_blood":
        refs.append("216")
        ask("breath", "사고 후 호흡측정이 불가능했는가?", b.breath_impossible, BLOOD)
        ask("consent", "채혈에 대한 동의를 받을 수 없는 상태였는가?", b.consent_impossible, BLOOD)
        ask(
            "transfer",
            "구조를 위해 사고현장에서 응급실 등으로 곧바로 이송됐는가?",
            b.direct_transfer,
            BLOOD,
        )
        ask("immediate", "사회통념상 범행 직후인가?", b.immediate, BLOOD)
        ask("signs", "현저한 증적 등 준현행범 요건을 확인했는가?", b.apparent_traces, "211")


def assess(facts: Investigation, as_of):
    if as_of is not None and (
        not isinstance(as_of, str) or date.fromisoformat(as_of).isoformat() != as_of
    ):
        raise ValueError("as_of")
    if not as_of or not EFFECTIVE <= as_of <= CHECKED:
        return BoundaryReview(
            as_of, "investigation", "date_review", (), (), ("적용 시점을 확인한다.",), (), {}
        )
    checks, refs, risks, notes, findings = [], [], [], [], {}

    def ask(key, question, value, basis, required=True):
        status = (
            FactStatus.MISSING
            if value is None
            else FactStatus.SATISFIED if value else FactStatus.UNSATISFIED
        )
        checks.append(Check(key, question, status, basis))
        refs.append(basis)
        if required and value is False:
            risks.append(key)

    if o := facts.opening:
        ask(
            "source",
            "고소·고발·신고·인지 등 수사 단서가 확인되는가?",
            None if o.source == "unknown" else True,
            "197",
        )
        if o.source in {"complaint", "accusation"}:
            ask("oral", "사법경찰관이 받은 고소·고발이 구술 방식인가?", o.oral, "237", False)
            if o.oral:
                ask("documented", "구술 고소·고발에 관해 서류를 작성했는가?", o.documented, "237")
        ask(
            "trigger",
            "출석조사·신문조서 작성·긴급체포·법정 영장 신청 등 개시 간주 행위를 구분했는가?",
            None if o.trigger == "unknown" else True,
            COMMENCEMENT,
        )
        if o.trigger in TRIGGERS:
            findings["trigger"] = o.trigger
            ask(
                "booked",
                "개시 간주 행위에 착수한 때 즉시 입건했는가?",
                o.registered_immediately,
                COMMENCEMENT,
            )
        if o.started is False:
            ask(
                "preliminary",
                "입건 전 조사에서 적법절차·인권 보호 및 신속 처리 요건을 지켰는가?",
                o.preliminary_safeguards,
                COMMENCEMENT,
            )
        ask("suspicion", "구체적 사실에 근거한 범죄혐의를 인식했는가?", o.suspicion, OPENING, False)
        ask("started", "실제로 수사 개시 행위를 했는가?", o.started, "197", False)
        if o.source == "recognition" and o.started:
            ask("recorded", "인지서 작성·편철 절차를 지켰는가?", o.recorded, OPENING)
        if o.suspicion is not None and o.started is not None:
            if o.suspicion != o.started:
                risks.append("opening_mismatch")
            findings["opening"] = "started" if o.started else "preliminary"
        notes.append("단서 접수나 서류 작성만으로 피의자 지위를 확정하지 않는다.")
    if s := facts.stop:
        ask(
            "grounds",
            "당시 사정상 합리적인 범죄 의심 또는 사건을 아는 사람이라는 근거가 있는가?",
            s.grounds,
            STOP,
        )
        ask("identification", "신분 증표를 제시했는가?", s.identification, POLICE, False)
        if s.identification is False:
            ask(
                "known",
                "경찰관 신분과 범죄 관련 검문 사유를 충분히 알고 있었는가?",
                s.identity_known,
                IDENTITY,
            )
            notes.append("증표 미제시 경위와 상대방의 인식을 함께 확인한다.")
        ask("explained", "소속·성명과 질문 목적·이유를 밝혔는가?", s.explained, POLICE)
        ask("answer", "답변을 거절할 자유가 보장됐는가?", s.free_to_decline, POLICE)
        ask(
            "stop_limit",
            "정지 방법이 강제처분에 이르지 않고 상황에 비례했는가?",
            s.proportionate,
            STOP,
        )
        ask(
            "belongings",
            "소지품 조사 여부와 실제 목적이 확인되는가?",
            None if s.belongings == "unknown" else True,
            POLICE,
        )
        findings["belongings"] = s.belongings
        if s.belongings == "evidence":
            ask(
                "separate",
                "흉기 확인을 넘어선 증거 탐색에 별도의 근거가 있는가?",
                s.separate_basis,
                "199",
            )
    if e := facts.escort:
        ask(
            "escort_basis",
            "검문상 동행인지 수사상 동행인지 확인했는가?",
            None if e.basis == "unknown" else True,
            "199",
        )
        ask("accepted", "거절할 수 있는 상황에서 실제로 동의했는가?", e.accepted, ESCORT)
        ask("exit", "동행 중 이탈과 도착 후 퇴거가 자유로웠는가?", e.free_to_leave, ESCORT)
        ask("objective", "객관적 사정상 자발적 동행임이 명백한가?", e.objective, ESCORT)
        refs.append("34")
        ask("access_request", "변호인 등의 접견 요구가 있었는가?", e.counsel_requested, COUNSEL, False)
        if e.counsel_requested:
            ask("access", "변호인 등의 접견교통을 보장했는가?", e.access_allowed, COUNSEL)
        if e.basis == "stop":
            ask(
                "relocate",
                "현장 질문이 불리하거나 교통에 방해되어 가까운 관서로 동행했는가?",
                e.relocation_needed,
                POLICE,
            )
            ask("destination", "동행 목적·이유와 장소를 알렸는가?", e.destination_explained, POLICE)
            ask("contact", "가족 등에게 알리거나 즉시 연락할 기회를 주었는가?", e.contact, POLICE)
            ask("advice", "변호인의 도움을 받을 권리를 알렸는가?", e.counsel_notice, POLICE)
            ask(
                "six_hours",
                "경찰관서 체류가 6시간 이내인가?",
                None if e.station_seconds is None else e.station_seconds <= 21600,
                POLICE,
            )
            refs.append(SIX)
            notes.append("6시간은 검문상 동행의 상한이다. 그 안에서도 강제 억류를 따로 검토한다.")
    if q := facts.questioning:
        ask(
            "targeted",
            "조사 대상자 본인에게 구체적 혐의를 인정했는가?",
            q.targeted,
            custody.STATUS,
            False,
        )
        if q.targeted:
            ask(
                "act",
                "그 혐의에 관해 수사를 개시하는 행위가 있었는가?",
                q.investigative_act,
                custody.STATUS,
                False,
            )
        ask(
            "attendance",
            "출석과 귀가가 실제로 자유로웠는가?",
            q.voluntary_attendance,
            "200" if q.suspect else "221" if q.suspect is False else "199",
        )
        findings["status"] = (
            "unresolved" if q.suspect is None else "suspect" if q.suspect else "witness"
        )
        if q.suspect:
            refs.append("244-3")
            if q.label in {"witness", "preliminary"}:
                notes.append(
                    "조사 명칭과 실질이 다르다. 혐의 인식 전후를 분리하여 고지 시점을 확인한다."
                )
        elif q.suspect is False:
            ask("witness_video", "참고인 진술을 영상녹화했는가?", q.witness_video, "221", False)
            if q.witness_video:
                ask("video_consent", "참고인 본인의 영상녹화 동의를 받았는가?", q.video_consent, "221")
    if facts.possible_arrest:
        refs.extend([ESCORT, FORCE])
        findings["custody"] = "possible_arrest"
        notes.append(
            "최초 자유 제한 시각과 체포 근거를 따로 확인한다. 후속 영장이나 체포로 앞선 하자를 해소하지 않는다."
        )
    if t := facts.entrapment:
        ask("agency", "유인자가 수사기관이거나 그 관여가 인정되는가?", t.agency_link, TRAP, False)
        ask("prior", "개입 전부터 해당 범의가 있었는가?", t.prior_intent, TRAP, False)
        ask("opportunity", "단순히 기회만 제공했는가?", t.opportunity_only, TRAP, False)
        ask("induced", "사술·계략으로 없던 범의를 유발했는가?", t.induced_by_scheme, TRAP, False)
        if t.agency_link and t.prior_intent is False and t.induced_by_scheme:
            risks.append("inducement")
            refs.extend([DISMISS, "327"])
            findings["entrapment"] = "prosecution_review"
            notes.append("위법한 유인에 기한 공소제기인지 확인한다. 공소기각과 증거 배제를 구별한다.")
        elif t.agency_link is False:
            findings["entrapment"] = "private_actor_review"
        elif t.prior_intent and t.opportunity_only and t.induced_by_scheme is False:
            findings["entrapment"] = "opportunity_review"
        else:
            findings["entrapment"] = "context_review"
    if facts.body:
        findings["body"] = facts.body.basis
        _body(facts.body, ask, refs)
    if not checks:
        ask("stage", "수사 단서와 검토할 조사 행위를 특정했는가?", None, "199")
    if risks:
        route = "procedure_risk"
    elif any(x.status == FactStatus.MISSING for x in checks):
        route = "needs_facts"
    elif findings.get("status") == "unresolved":
        route = "status_review"
    elif findings.get("entrapment") in {"context_review", "private_actor_review"}:
        route = findings["entrapment"]
    else:
        route = "criteria_review"
    return BoundaryReview(
        as_of,
        "investigation",
        route,
        tuple(checks),
        tuple(dict.fromkeys(refs)),
        tuple(notes),
        tuple(risks),
        findings,
    )
