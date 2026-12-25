"""Review a judicial police seizure and link its facts to the exclusion screen."""

from __future__ import annotations

from dataclasses import dataclass, replace

from . import exclusion
from .custody import _article
from .evidence_review import EDITION, Check, EvidenceScreen
from .legal_schema import FactStatus

CHECKED = exclusion.SEARCH_CHECKED
RELATED = "2017도13458"
DIGITAL = "2011모1839"
SELECTED = "2017도13263"
SUBMITTED = "2016도348"
CONTROL = "2021도11170"
ABANDONED = "2021도1181"
RETURN = "2024도10062"
ARREST = {"arrest_scene", "emergency_arrest"}
BASES = {"warrant", "crime_scene", "voluntary", "abandoned", "unknown"} | ARREST


@dataclass(frozen=True)
class Digital:
    selected_only: bool | None = None
    offsite: bool | None = None
    removal_justified: bool | None = None
    offsite_participation: bool | None = None
    safeguarded: bool | None = None
    controller_checked: bool | None = None
    unrelated_found: bool | None = None
    stopped: bool | None = None
    resumed: bool | None = None
    separate_warrant: bool | None = None
    separate_participation: bool | None = None

    def __post_init__(self):
        exclusion._validate(self, {})
        if self.offsite is not True and (
            self.removal_justified is not None or self.offsite_participation is not None
        ):
            raise ValueError("offsite steps require offsite=true")
        if self.unrelated_found is not True and (self.stopped is not None or self.resumed is not None):
            raise ValueError("further search requires unrelated_found=true")
        if self.resumed is not True and (
            self.separate_warrant is not None or self.separate_participation is not None
        ):
            raise ValueError("separate procedure requires resumed=true")


@dataclass(frozen=True)
class Seizure:
    as_of: str | None = None
    basis: str = "unknown"
    necessary: bool | None = None
    inventory: bool | None = None
    digital: Digital | None = None
    # Optional downstream facts. The caller cannot change the actor, method or date.
    collection: exclusion.Collection | None = None
    issued: bool | None = None
    within_scope: bool | None = None
    objective_link: bool | None = None
    personal_link: bool | None = None
    presentation: bool | None = None
    copy: bool | None = None
    notice: bool | None = None
    notice_exception: bool | None = None
    participation: bool | None = None
    eligible_holder: bool | None = None
    voluntary: bool | None = None
    submitted_scope: bool | None = None
    rights_relinquished: bool | None = None
    lawful_arrest: bool | None = None
    at_arrest: bool | None = None
    held_by_arrestee: bool | None = None
    seizure_seconds: int | None = None
    at_crime: bool | None = None
    urgent: bool | None = None
    continued: bool | None = None
    prompt_application: bool | None = None
    request_seconds: int | None = None
    post_issued: bool | None = None
    post_prompt: bool | None = None
    returned_immediately: bool | None = None

    def __post_init__(self):
        if isinstance(self.digital, dict):
            object.__setattr__(self, "digital", Digital(**self.digital))
        if self.digital is not None and not isinstance(self.digital, Digital):
            raise ValueError("digital must be an object")
        if self.collection is None or isinstance(self.collection, dict):
            facts = exclusion.Collection(
                as_of=self.as_of, collector="investigator", method="search", **(self.collection or {})
            )
            object.__setattr__(self, "collection", facts)
        c = self.collection
        if not isinstance(c, exclusion.Collection) or (c.as_of, c.collector, c.method) != (
            self.as_of,
            "investigator",
            "search",
        ):
            raise ValueError("inconsistent collection")
        exclusion._validate(
            self,
            {"basis": BASES},
            ("as_of", "digital", "collection", "seizure_seconds", "request_seconds"),
        )
        for v in (self.seizure_seconds, self.request_seconds):
            if v is not None and (type(v) is not int or v < 0):
                raise ValueError("use nonnegative whole seconds from arrest")
        if (
            self.request_seconds is not None
            and self.seizure_seconds is not None
            and self.request_seconds < self.seizure_seconds
        ):
            raise ValueError("post-warrant request precedes seizure")
        for allowed, keys in [
            (
                self.basis == "warrant",
                "issued within_scope objective_link personal_link presentation copy notice",
            ),
            (self.basis == "warrant" and self.notice is False, "notice_exception"),
            (
                self.basis == "warrant" or (self.digital is not None and self.basis != "abandoned"),
                "participation",
            ),
            (self.basis == "voluntary", "eligible_holder voluntary submitted_scope"),
            (self.basis == "abandoned", "rights_relinquished"),
            (self.basis in ARREST, "lawful_arrest continued"),
            (self.basis == "arrest_scene", "at_arrest"),
            (self.basis == "emergency_arrest", "held_by_arrestee seizure_seconds"),
            (self.basis in {"emergency_arrest", "crime_scene"}, "urgent"),
            (self.basis == "crime_scene", "at_crime post_prompt"),
            (self.continued is True, "prompt_application request_seconds"),
            (self.continued is True or self.basis == "crime_scene", "post_issued"),
            (self.post_issued is False, "returned_immediately"),
        ]:
            if not allowed:
                for key in keys.split():
                    if getattr(self, key) is not None:
                        raise ValueError(key)
        if self.basis == "unknown" and any(
            v is not None for v in (self.necessary, self.inventory, self.digital, self.participation)
        ):
            raise ValueError("select a basis before entering procedure facts")
        if self.basis == "abandoned" and self.digital and self.digital != Digital():
            raise ValueError("abandoned media require a separate scope review")
        if self.digital and self.digital.controller_checked is not None and self.basis != "voluntary":
            raise ValueError("controller_checked requires voluntary submission")


@dataclass(frozen=True)
class SearchReview(EvidenceScreen):
    exclusion_route: str | None
    derivative_route: str | None
    risks: tuple[str, ...]
    seizure_seconds: int | None = None
    request_seconds: int | None = None

    knowledge_id = "kr.criminal.search_seizure"
    title = "압수·수색과 영장주의 검토"
    statutes = {
        **exclusion.ExclusionReview.statutes,
        **{k: _article(k) for k in ("130", "131", "132", "133", "134", "135", "218-2")},
        **{
            str(n): (
                f"{EDITION} 제{n}조",
                f"https://www.law.go.kr/LSW/lsSideInfoP.do?docCls=jo&joBrNo=00&joNo={n:04d}&lsiSeq=290189&urlMode=lsScJoRltInfoR",
            )
            for n in (106, 118, 121, 122, 123, 125, 126, 129, 215, 216, 217, 218, 219)
        },
    }
    precedents = {
        **exclusion.ExclusionReview.precedents,
        "94모51": "소유권이나 환부청구권 포기와 수사기관의 환부의무",
        RELATED: "영장 기재 혐의와 증거 사이의 구체적 관련성",
        DIGITAL: "매체 반출과 탐색, 별건 발견 시 별도 절차",
        SELECTED: "선별을 마친 이미지 파일의 분석과 상세목록",
        SUBMITTED: "임의제출한 매체에서 탐색할 정보의 범위",
        CONTROL: "임의제출자 외 실질적 피압수자의 판단",
        ABANDONED: "유류한 매체의 권리 포기와 그 외관",
        RETURN: "범죄장소 압수 후 영장 기각과 반환 시점",
    }


def _within(seconds, hours):
    return None if seconds is None else seconds <= hours * 3600


def _digital(d, basis, ask):
    if basis == "voluntary":
        ask(
            "controller",
            "제출자 외에도 실질적 지배·관리와 처분권을 가진 참여권자가 있는지 확인했는가?",
            d.controller_checked,
            CONTROL,
        )
    ask("selection", "최종 복제·출력한 파일을 허용된 범위로 한정했는가?", d.selected_only, "106")
    ask("safeguards", "무관정보의 임의 복제와 이용을 막았는가?", d.safeguarded, DIGITAL)
    ask("offsite", "원본이나 전체 복제본을 반출했는가?", d.offsite, DIGITAL, False)
    if d.offsite:
        ask(
            "removal",
            "현장 선별 불가능 또는 현저한 곤란 등 반출 근거와 조건을 확인했는가?",
            d.removal_justified,
            DIGITAL,
        )
        ask(
            "offsite_rights",
            "반출 후 탐색·복제 단계에서도 별도로 참여 기회를 보장했는가?",
            d.offsite_participation,
            DIGITAL,
        )
    ask("discovery", "탐색 중 별건 정보를 우연히 발견했는가?", d.unrelated_found, DIGITAL, False)
    if d.unrelated_found:
        ask("stop", "발견 즉시 별건에 대한 추가 탐색을 멈췄는가?", d.stopped, DIGITAL)
        ask("resumed", "별건 정보에 대해 추가 탐색이나 압수를 했는가?", d.resumed, DIGITAL, False)
        if d.resumed:
            ask(
                "separate",
                "별건 탐색을 재개하기 전에 별도 영장을 받았는가?",
                d.separate_warrant,
                DIGITAL,
            )
            ask(
                "separate_rights",
                "별건 절차에서 새로 참여 기회를 보장했는가?",
                d.separate_participation,
                DIGITAL,
            )


def _post(s, ask):
    if s.basis in ARREST:
        ask("continued", "계속 압수할 필요가 있었는가?", s.continued, "217", False)
        if not s.continued:
            return
        ask(
            "application",
            "사법경찰관이 검사에게 지체 없이 영장을 신청했는가?",
            s.prompt_application,
            "217",
        )
        ask(
            "request",
            "체포한 때부터 48시간 이내에 검사가 영장을 청구했는가?",
            _within(s.request_seconds, 48),
            "217",
        )
        ask("post", "계속 압수를 위한 영장이 발부됐는가?", s.post_issued, "217")
    else:
        ask("post", "범죄장소 압수 후 영장을 발부받았는가?", s.post_issued, "216")
        ask("prompt", "지체 없는 사후영장 절차를 준수했는가?", s.post_prompt, "216")
    if s.post_issued is False:
        ask(
            "return",
            "영장 기각 등 미발부 시 즉시 반환했는가?",
            s.returned_immediately,
            RETURN if s.basis == "crime_scene" else "217",
        )


def assess(s: Seizure) -> SearchReview:
    downstream = exclusion.assess(s.collection)
    if downstream.route == "date_review":
        return SearchReview(s.as_of, s.basis, "date_review", (), (), downstream.notes, None, None, ())
    checks, risks, notes = [], [], []

    def ask(key, question, value, ref, require=True):
        status = (
            FactStatus.MISSING
            if value is None
            else FactStatus.SATISFIED if value else FactStatus.UNSATISFIED
        )
        checks.append(Check(key, question, status, ref))
        if require and value is False:
            risks.append(key)

    b = s.basis
    if b == "unknown":
        ask("basis", "어떤 영장 또는 무영장 압수 근거를 주장하는가?", None, "215")
    else:
        ask(
            "necessity",
            "수사상 필요한 압수였는가?",
            s.necessary,
            {"warrant": "215", "voluntary": "218", "abandoned": "218", "emergency_arrest": "217"}.get(
                b, "216"
            ),
        )
        ask(
            "inventory",
            "압수물과 해당 파일을 특정한 목록을 적시에 대상자에게 교부했는가?",
            s.inventory,
            "129",
        )
    if b == "warrant":
        ask(
            "issued",
            "혐의 정황과 사법경찰관 신청·검사 청구·판사 발부 절차를 확인했는가?",
            s.issued,
            "215",
        )
        ask("scope", "집행 장소·대상·기간과 방법이 영장 범위 안인가?", s.within_scope, "215")
        ask(
            "objective",
            "단순 유사성을 넘어 혐의사실과 구체적으로 관련되는가?",
            s.objective_link,
            RELATED,
        )
        ask(
            "personal", "영장 기재 대상자 또는 공범 등 인적 관련성이 있는가?", s.personal_link, RELATED
        )
        ask(
            "presentation",
            "각 피처분자에게 영장을 제시했거나 법정 예외가 있는가?",
            s.presentation,
            "118",
        )
        ask("copy", "사본 교부 대상 및 예외를 확인하고 필요한 교부를 마쳤는가?", s.copy, "118")
        ask("notice", "일시·장소를 참여권자별로 미리 통지했는가?", s.notice, "122", False)
        if s.notice is False:
            ask(
                "notice_exception",
                "명시적 불참 의사나 급속을 요하는 사정이 있는가?",
                s.notice_exception,
                "122",
            )
    elif b == "voluntary":
        ask("holder", "소유자·소지자·보관자 등 제출 권한이 확인되는가?", s.eligible_holder, "218")
        ask("voluntary", "강제 없이 자발적으로 제출했음이 확인되는가?", s.voluntary, "218")
        ask(
            "submitted",
            "제출 의사와 그 동기가 된 혐의에 비추어 범위를 준수했는가?",
            s.submitted_scope,
            SUBMITTED if s.digital else "218",
        )
    elif b == "abandoned":
        ask(
            "abandoned",
            "단순 분실과 구별하여 권리 포기 또는 그렇게 볼 객관적 외관을 확인했는가?",
            s.rights_relinquished,
            ABANDONED,
        )
        notes.append(
            "유류물의 성격과 권리 포기 여부를 개별 검토한다. 영장에 의한 전자정보 선별·참여 기준의 기계적 적용을 보류한다."
        )
    elif b in ARREST or b == "crime_scene":
        if b == "crime_scene":
            ask("scene", "범행 중 또는 직후의 범죄장소인가?", s.at_crime, "216")
            ask("urgent", "긴급하여 사전영장을 받을 수 없었는가?", s.urgent, "216")
        elif b == "arrest_scene":
            ask("arrest", "적법한 체포·구속에 수반했는가?", s.lawful_arrest, "216")
            ask("scene", "체포현장의 시간적·장소적 범위 안인가?", s.at_arrest, "216")
        else:
            ask("arrest", "제200조의3에 따른 적법한 긴급체포인가?", s.lawful_arrest, "217")
            ask("held", "긴급체포된 자가 소유·소지·보관하는 물건인가?", s.held_by_arrestee, "217")
            ask("urgent", "긴급히 압수할 필요가 있었는가?", s.urgent, "217")
            ask(
                "seizure",
                "체포한 때부터 24시간 이내에 압수했는가?",
                _within(s.seizure_seconds, 24),
                "217",
            )
        _post(s, ask)
    if b not in {"unknown", "abandoned"}:
        if b == "warrant" or s.digital:
            ask(
                "participation",
                "당사자와 변호인 등의 참여 기회 보장 여부와 예외를 확인했는가?",
                s.participation,
                "121",
            )
        if s.digital:
            _digital(s.digital, b, ask)
    if risks:
        route = "conflict_review" if s.collection.violation is False else "procedure_risk"
        notes.append("위험 표시만으로 위법 여부를 확정하지 않는다. 검수자의 위법 판단과 대조한다.")
    elif any(c.status == FactStatus.MISSING for c in checks):
        route = "needs_facts"
    else:
        route = "criteria_review"
    refs = dict.fromkeys(["219", *(c.basis for c in checks), *downstream.references])
    if s.digital and b in {"warrant", "voluntary"}:
        refs[SELECTED] = None
        notes.append(
            "이미 선별해 압수를 마친 파일만 분석한 경우와 미선별 매체의 반출 후 탐색을 구별한다."
        )
    checks.extend(replace(c, key="exclusion." + c.key) for c in downstream.checks)
    return SearchReview(
        s.as_of,
        b,
        route,
        tuple(checks),
        tuple(refs),
        tuple(notes) + downstream.notes,
        downstream.route,
        downstream.derivative_route,
        tuple(risks),
        s.seizure_seconds,
        s.request_seconds,
    )
