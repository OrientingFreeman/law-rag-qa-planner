"""Judicial police arrest, pretrial detention and suspect interview checklists."""

from __future__ import annotations

from dataclasses import dataclass, fields
from datetime import date

from .evidence_review import EDITION, EFFECTIVE, Check, EvidenceScreen
from .legal_schema import FactStatus

CHECKED = "2026-12-24"
NECESSITY, NOTICE, HANDOVER = "2011도3682", "2011도7193", "2011도12927"
STATUS, WARNING, COUNSEL = "2011도8125", "2008도8213", "2008모793"
FLAGRANT = {"flagrant", "quasi"}
ARTICLES = (
    "70",
    "87",
    "200-2",
    "200-3",
    "200-4",
    "200-5",
    "200-6",
    "201",
    "201-2",
    "202",
    "203",
    "203-2",
    "205",
    "208",
    "209",
    "211",
    "212",
    "213",
    "213-2",
    "214",
    "214-2",
    "214-3",
    "243",
    "243-2",
    "244",
    "244-2",
    "244-3",
    "244-4",
)


def _article(key):
    number, _, suffix = key.partition("-")
    title = f"{EDITION} 제{number}조" + ("의" + suffix if suffix else "")
    return title, (
        "https://www.law.go.kr/LSW/lsSideInfoP.do?docCls=jo"
        f"&joBrNo={suffix.zfill(2)}&joNo={number.zfill(4)}&lsiSeq=290189&urlMode=lsScJoRltInfoR"
    )


@dataclass(frozen=True)
class Procedure(EvidenceScreen):
    risks: tuple[str, ...]
    timing: dict

    knowledge_id = "kr.criminal.custody"
    title = "신병 확보와 피의자신문 검토"
    statutes = {k: _article(k) for k in ARTICLES}
    precedents = {
        NECESSITY: "현행범 체포 당시의 필요성",
        NOTICE: "현행범 체포 고지 시점과 제압 상황",
        HANDOVER: "일반인의 현행범 체포 후 인도 및 구속영장 청구 기산점",
        STATUS: "수사 개시와 실질적 피의자 지위",
        WARNING: "신문 전 진술거부권 불고지와 임의성의 구별",
        COUNSEL: "변호인 참여 제한의 정당한 사유",
    }


def _validate(obj, categories, numbers=()):
    for field in fields(obj):
        key = field.name
        value = getattr(obj, key)
        if key in categories:
            if not isinstance(value, str) or value not in categories[key]:
                raise ValueError(key)
        elif value is not None:
            if key in numbers:
                if type(value) is not int or value < 0:
                    raise ValueError(key)
            elif type(value) is not bool:
                raise ValueError(key)


def _only(obj, condition, names):
    if not condition:
        for name in names.split():
            if getattr(obj, name) is not None:
                raise ValueError(f"inapplicable fact: {name}")


def _either(*values):
    return True if True in values else None if None in values else False


@dataclass(frozen=True)
class Arrest:
    basis: str = "unknown"
    suspicion: bool | None = None
    minor: bool | None = None
    summons_ground: bool | None = None
    minor_exception: bool | None = None
    warrant_procedure: bool | None = None
    serious: bool | None = None
    flight: bool | None = None
    destruction: bool | None = None
    urgent: bool | None = None
    approval: bool | None = None
    written: bool | None = None
    immediacy: bool | None = None
    statutory_sign: bool | None = None
    necessary: bool | None = None
    private: bool | None = None
    prompt_handover: bool | None = None
    grounds_explained: bool | None = None
    counsel_notice: bool | None = None
    opportunity: bool | None = None
    timely_notice: bool | None = None
    notified: bool | None = None
    review_informed: bool | None = None

    def __post_init__(self):
        _validate(self, {"basis": FLAGRANT | {"warrant", "emergency", "unknown"}})
        if self.basis == "unknown" and any(
            getattr(self, f.name) is not None for f in fields(self) if f.name != "basis"
        ):
            raise ValueError("select an arrest basis first")
        _only(self, self.basis == "warrant", "summons_ground warrant_procedure")
        _only(self, self.basis == "emergency", "serious flight destruction urgent approval written")
        _only(self, self.basis in FLAGRANT, "necessary private")
        _only(self, self.basis == "flagrant", "immediacy")
        _only(self, self.basis == "quasi", "statutory_sign")
        _only(self, self.private is True, "prompt_handover")
        _only(self, self.basis in FLAGRANT | {"warrant"}, "minor")
        _only(self, self.minor is True, "minor_exception")


@dataclass(frozen=True)
class Detention:
    # The presence of an Arrest object identifies a post-arrest application.
    outcome: str = "unknown"
    elapsed_seconds: int | None = None
    excluded_seconds: int | None = None
    prompt_application: bool | None = None
    arrest_report_attached: bool | None = None
    release_prompt: bool | None = None
    release_report: bool | None = None
    police_applied: bool | None = None
    prosecutor_informed: bool | None = None
    suspicion: bool | None = None
    minor: bool | None = None
    no_fixed_home: bool | None = None
    destruction: bool | None = None
    flight: bool | None = None
    warrant_procedure: bool | None = None
    hearing_compliant: bool | None = None
    hearing_counsel: bool | None = None
    notified: bool | None = None
    review_informed: bool | None = None
    # Days are already adjusted by the reviewer for the relevant statutory exclusions.
    police_days: int | None = None
    prosecutor_days: int | None = None
    extension_days: int | None = None
    extension_authorized: bool | None = None

    def __post_init__(self):
        _validate(
            self,
            {"outcome": {"unknown", "not_requested", "pending", "denied", "granted"}},
            {
                "elapsed_seconds",
                "excluded_seconds",
                "police_days",
                "prosecutor_days",
                "extension_days",
            },
        )
        if self.excluded_seconds is not None and (
            self.elapsed_seconds is None or self.excluded_seconds > self.elapsed_seconds
        ):
            raise ValueError("excluded_seconds must fit in elapsed_seconds")
        _only(
            self,
            self.outcome in {"pending", "denied", "granted"},
            "elapsed_seconds excluded_seconds prompt_application arrest_report_attached suspicion minor no_fixed_home destruction flight warrant_procedure hearing_compliant hearing_counsel",
        )
        _only(self, self.outcome == "granted", "police_days prosecutor_days notified review_informed")
        _only(self, self.prosecutor_days is not None, "extension_days")
        _only(self, bool(self.extension_days), "extension_authorized")
        _only(
            self,
            self.outcome in {"denied", "not_requested"} or self.elapsed_seconds is not None,
            "release_prompt",
        )
        _only(self, self.outcome == "not_requested", "release_report police_applied")
        _only(self, self.police_applied is False, "prosecutor_informed")


@dataclass(frozen=True)
class Interview:
    suspect: bool | None = None
    silence: bool | None = None
    no_disadvantage: bool | None = None
    use_warning: bool | None = None
    assistance: bool | None = None
    rights_recorded: bool | None = None
    counsel_requested: bool | None = None
    counsel_allowed: bool | None = None
    restriction_justified: bool | None = None
    participation_recorded: bool | None = None
    officer_present: bool | None = None
    record_reviewed: bool | None = None
    process_recorded: bool | None = None
    video: bool | None = None
    video_notice: bool | None = None
    video_complete: bool | None = None
    video_sealed: bool | None = None
    replay_requested: bool | None = None
    replay_compliant: bool | None = None

    def __post_init__(self):
        _validate(self, {})
        _only(
            self, self.suspect is True, " ".join(f.name for f in fields(self) if f.name != "suspect")
        )
        _only(self, self.counsel_requested is True, "counsel_allowed participation_recorded")
        _only(self, self.counsel_allowed is False, "restriction_justified")
        _only(self, self.video is True, "video_notice video_complete video_sealed replay_requested")
        _only(self, self.replay_requested is True, "replay_compliant")


def _arrest(a, ask, refs):
    b = a.basis
    if b == "unknown":
        refs.extend(["200-3", "211"])
        ask("basis", "체포의 근거와 주체를 확인했는가?", None, "200-2")
        return
    if b == "warrant":
        refs.append("200-6")
        ask("suspicion", "범죄혐의의 상당한 이유가 있었는가?", a.suspicion, "200-2")
        ask("summons", "정당한 이유 없는 출석 불응 또는 그 우려가 있는가?", a.summons_ground, "200-2")
        ask(
            "warrant",
            "체포 필요성과 영장 신청·청구·발부 및 집행 절차를 확인했는가?",
            a.warrant_procedure,
            "200-2",
        )
    elif b == "emergency":
        refs.append("200-6")
        ask("suspicion", "범죄혐의의 상당한 이유가 있었는가?", a.suspicion, "200-3")
        ask(
            "serious",
            "법정형이 사형·무기 또는 장기 3년 이상의 징역·금고에 해당하는가?",
            a.serious,
            "200-3",
        )
        ask(
            "risk",
            "증거인멸 염려 또는 도망·도망 우려가 있는가?",
            _either(a.destruction, a.flight),
            "200-3",
        )
        ask(
            "urgency",
            "체포영장을 받을 시간적 여유가 없고 긴급체포 사유를 알렸는가?",
            a.urgent,
            "200-3",
        )
        ask("approval", "즉시 검사 승인을 받았는가?", a.approval, "200-3")
        ask("written", "필수 내용을 담은 긴급체포서를 즉시 작성했는가?", a.written, "200-3")
    else:
        refs.extend(["212", "213-2"])
        ask("identity", "범인과 범죄가 체포 당시 명백했는가?", a.suspicion, NECESSITY)
        if b == "flagrant":
            ask("immediacy", "실행 중 또는 실행 직후에 해당하는가?", a.immediacy, "211")
        else:
            ask(
                "sign",
                "준현행범의 법정 징표와 범행의 시간적 접착성이 확인되는가?",
                a.statutory_sign,
                "211",
            )
        ask(
            "necessity",
            "체포 당시 도망·증거인멸 우려 등 체포 필요성이 있었는가?",
            a.necessary,
            NECESSITY,
        )
        ask("private", "일반인이 먼저 체포했는가?", a.private, "213", False)
        if a.private:
            ask(
                "handover",
                "불필요한 지체 없이 사법경찰관리에게 인도했는가?",
                a.prompt_handover,
                HANDOVER,
            )
    if b != "emergency":
        basis = "200-2" if b == "warrant" else "214"
        ask("minor", "다액 50만원 이하 벌금·구류·과료 사건인가?", a.minor, basis, False)
        if a.minor:
            ask(
                "minor_exception",
                (
                    "일정한 주거가 없거나 정당한 이유 없이 실제 출석을 거부했는가?"
                    if b == "warrant"
                    else "범인의 주거가 불분명한가?"
                ),
                a.minor_exception,
                basis,
            )
    ask("grounds", "경찰이 피의사실 요지와 체포 이유를 알렸는가?", a.grounds_explained, "200-5")
    ask("counsel", "변호인 선임 가능성을 고지했는가?", a.counsel_notice, "200-5")
    ask("opportunity", "변명할 기회를 부여했는가?", a.opportunity, "200-5")
    ask(
        "timing",
        "체포·인도 경위에 맞는 시점에 고지했는가?",
        a.timely_notice,
        NOTICE if b in FLAGRANT else "200-5",
    )
    ask("notification", "변호인 등 통지 대상과 시기·방법을 지켰는가?", a.notified, "87")
    ask("review", "적부심사 청구권을 피의자와 지정인에게 알렸는가?", a.review_informed, "214-2")


def _detention(d, a, ask, refs, timing):
    emergency = a is not None and a.basis == "emergency"
    basis = "200-4" if emergency else "200-2"
    if a and a.basis in FLAGRANT:
        refs.append("213-2")
    if a and a.basis == "unknown":
        refs.append("200-4")
        ask("basis", "어떤 체포 절차를 적용하는가?", None, "200-2")
    _only(d, emergency, "prompt_application arrest_report_attached release_report police_applied")
    _only(d, a is not None, "elapsed_seconds excluded_seconds release_prompt")
    if d.outcome == "unknown":
        ask("outcome", "구속영장 청구·발부 경과가 확인되는가?", None, "201")
        return
    if d.outcome == "not_requested":
        if not a:
            raise ValueError("not_requested requires an arrest")
        ask("release", "미청구 시 적용되는 석방 시점을 지켰는가?", d.release_prompt, basis)
        if emergency:
            ask("applied", "경찰이 검사에게 구속영장을 신청했는가?", d.police_applied, basis, False)
            if d.police_applied is False:
                ask(
                    "prosecutor_informed",
                    "미신청 석방 후 즉시 검사에게 통보했는가?",
                    d.prosecutor_informed,
                    basis,
                )
            ask(
                "release_report",
                "석방일부터 30일 안에 검사가 서면과 긴급체포서 사본으로 법원에 통지했는가?",
                d.release_report,
                basis,
            )
        return
    late = False
    if a:
        if emergency:
            ask("prompt", "지체 없이 구속영장을 신청했는가?", d.prompt_application, basis)
            ask("attached", "긴급체포서를 첨부했는가?", d.arrest_report_attached, basis)
        start = "arrest"
        if a.basis == "unknown" or (a.basis in FLAGRANT and a.private is None):
            start = None
        elif a.private:
            refs.append(HANDOVER)
            start = "handover" if a.prompt_handover else None
        refs.append("214-2")
        net = None
        if start and d.excluded_seconds is not None:
            net = d.elapsed_seconds - d.excluded_seconds
            late = net > 48 * 3600
        timing.update(
            start=start,
            elapsed_seconds=d.elapsed_seconds,
            excluded_seconds=d.excluded_seconds,
            counted_seconds=net,
        )
        ask(
            "request",
            "기산점과 적부심 불산입 시간을 확인해 검사 청구가 48시간 이내인가?",
            None if net is None else not late,
            basis,
        )
    if late or (a and d.outcome == "denied"):
        ask(
            "release",
            "청구 시한 경과나 기각 직후 필요한 석방 조치를 했는가?",
            d.release_prompt,
            basis if late or emergency else "201",
        )
    elif d.release_prompt is not None:
        raise ValueError("release_prompt requires a known release issue")
    ask("suspicion", "범죄혐의의 상당한 이유가 있는가?", d.suspicion, "201")
    ask("minor", "다액 50만원 이하 벌금·구류·과료 사건인가?", d.minor, "201", False)
    if d.minor is not None:
        ask(
            "ground",
            (
                "경미사건에서 일정한 주거가 없는가?"
                if d.minor
                else "주거 부정·증거인멸 염려·도망 또는 그 우려 중 하나가 있는가?"
            ),
            d.no_fixed_home if d.minor else _either(d.no_fixed_home, d.destruction, d.flight),
            "201" if d.minor else "70",
        )
    ask("warrant", "신청·청구와 법관의 영장 심사 절차를 지켰는가?", d.warrant_procedure, "201")
    ask(
        "hearing",
        (
            "지체 없이, 특별한 사정이 없으면 청구 다음 날까지 심문했는가?"
            if a
            else "미체포자의 구인 후 심문 절차나 도망 등 심문 불능 예외를 확인했는가?"
        ),
        d.hearing_compliant,
        "201-2",
    )
    ask(
        "counsel", "심문 시 변호인이 없으면 직권 선정하는 절차를 지켰는가?", d.hearing_counsel, "201-2"
    )
    if d.outcome == "pending":
        ask("decision", "영장 발부 또는 기각 후 조치가 확인되었는가?", None, "201")
    if d.outcome != "granted":
        return
    refs.extend(["209", "203-2", "214-2"])
    ask("notice", "구속 사유 고지·변명 기회와 변호인 등 통지 절차를 확인했는가?", d.notified, "209")
    ask("review", "적부심사 청구권을 피의자와 지정인에게 알렸는가?", d.review_informed, "214-2")
    timing.update(
        police_days=d.police_days, prosecutor_days=d.prosecutor_days, extension_days=d.extension_days
    )
    ask(
        "police_period",
        "기산일·불산입을 반영한 경찰 구속기간이 인치·석방 전 10일 이내인가?",
        None if d.police_days is None else d.police_days <= 10,
        "202",
    )
    if d.prosecutor_days is not None:
        refs.append("203")
        if d.extension_days:
            ask(
                "extension", "법관의 1회 허가와 연장 요건을 충족했는가?", d.extension_authorized, "205"
            )
            ask("extension_limit", "연장 기간이 10일 이하인가?", d.extension_days <= 10, "205")
        limit = 10
        if d.extension_authorized and d.extension_days <= 10:
            limit += d.extension_days
        known = (
            d.prosecutor_days <= 10
            or d.prosecutor_days > 20
            or d.extension_days == 0
            or d.extension_authorized is not None
        )
        ask(
            "prosecutor_period",
            "검사의 구속기간이 확인된 법정 한도 이내인가?",
            d.prosecutor_days <= limit if known else None,
            "203",
        )


def _interview(i, ask, refs):
    ask("status", "실질적으로 범죄혐의를 인정하여 수사를 개시한 피의자인가?", i.suspect, STATUS, False)
    if not i.suspect:
        return
    refs.append(WARNING)
    for key, prompt in [
        ("silence", "일체의 진술과 개별 질문에 대한 거부권을 신문 전에 알렸는가?"),
        ("no_disadvantage", "침묵으로 불이익을 받지 않음을 미리 알렸는가?"),
        ("use_warning", "권리 포기 후 진술이 유죄의 증거가 될 수 있음을 미리 알렸는가?"),
        ("assistance", "변호인 참여 등 조력권을 미리 알렸는가?"),
        (
            "rights_recorded",
            "두 권리의 행사 여부를 묻고 답변을 자필 또는 기명날인·서명 방식으로 기록했는가?",
        ),
    ]:
        ask(key, prompt, getattr(i, key), "244-3")
    ask("requested", "적법한 변호인 참여 신청이 있었는가?", i.counsel_requested, "243-2", False)
    if i.counsel_requested:
        ask("allowed", "변호인 참여를 허용했는가?", i.counsel_allowed, "243-2", False)
        if i.counsel_allowed is False:
            ask(
                "restriction",
                "참여 제한을 정당화하는 객관적인 사정이 있는가?",
                i.restriction_justified,
                COUNSEL,
            )
        ask(
            "participation_record",
            "참여와 제한에 관한 사항을 조서에 남겼는가?",
            i.participation_recorded,
            "243-2",
        )
    ask("officer", "사법경찰관리의 참여가 있었는가?", i.officer_present, "243")
    ask(
        "record",
        "조서 작성·열람·정정·서명 절차를 이의 유무에 맞게 지켰는가?",
        i.record_reviewed,
        "244",
    )
    ask("process", "도착·조사 시각 등 진행 경과를 기록했는가?", i.process_recorded, "244-4")
    ask("video", "영상녹화를 실시했는가?", i.video, "244-2", False)
    if i.video:
        ask("video_notice", "녹화 사실을 사전에 알렸는가?", i.video_notice, "244-2")
        ask(
            "whole", "개시부터 종료까지 전 과정과 객관적 정황을 녹화했는가?", i.video_complete, "244-2"
        )
        ask("sealed", "원본 봉인과 기명날인·서명 절차를 지켰는가?", i.video_sealed, "244-2")
        ask(
            "replay_requested",
            "피의자 또는 변호인이 재생을 요구했는가?",
            i.replay_requested,
            "244-2",
            False,
        )
        if i.replay_requested:
            ask("replay", "재생과 이의 서면 첨부 의무를 준수했는가?", i.replay_compliant, "244-2")


def assess(facts, as_of, *, arrest=None):
    if as_of is not None and (
        not isinstance(as_of, str) or date.fromisoformat(as_of).isoformat() != as_of
    ):
        raise ValueError("as_of")
    if arrest is not None and not (isinstance(arrest, Arrest) and isinstance(facts, Detention)):
        raise ValueError("arrest context requires a detention")
    name = {Arrest: "arrest", Detention: "detention", Interview: "interview"}[type(facts)]
    if not as_of or not EFFECTIVE <= as_of <= CHECKED:
        return Procedure(
            as_of, name, "date_review", (), (), ("적용 시점과 경과규정을 확인한다.",), (), {}
        )
    checks, refs, risks, notes, timing = [], [], [], [], {}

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

    if isinstance(facts, Arrest):
        _arrest(facts, ask, refs)
    elif isinstance(facts, Detention):
        _detention(facts, arrest, ask, refs, timing)
    else:
        _interview(facts, ask, refs)
    if isinstance(facts, Interview) and facts.suspect is False:
        route = "status_review"
        notes.append("참고인 조사와 실질적 피의자신문을 구분하고 별도 진술 절차를 검토한다.")
    elif risks:
        route = "procedure_risk"
        notes.append("절차상 위험과 위법성·인과관계는 별도로 검토한다.")
    elif any(c.status == FactStatus.MISSING for c in checks):
        route = "needs_facts"
    else:
        route = "criteria_review"
    return Procedure(
        as_of,
        name,
        route,
        tuple(checks),
        tuple(dict.fromkeys(refs)),
        tuple(notes),
        tuple(risks),
        timing,
    )
