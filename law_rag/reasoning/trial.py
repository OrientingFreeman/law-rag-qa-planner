"""One charge, one defense and one evidentiary item at the specified trial stage."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone

from .custody import _article
from .evidence_review import EFFECTIVE
from .prosecution import CHECKED, Procedure, _Facts

COUNSEL, CROSS = "2024도6203", "2009도9344"
KST = timezone(timedelta(hours=9))
ARTICLES = """30 31 32 33 34 35 51 56 66 146 148 149 150 156 159 160 161-2 163 165-2
184 266 266-2 266-3 266-4 266-5 266-6 266-7 266-8 266-9 266-10 266-11 266-12 266-13
266-14 266-15 266-16 267 269 270 273 275 276 277 277-2 278 279 281 282 283 283-2 284
285 286 286-2 286-3 287 290 291 291-2 292 292-2 293 294 294-2 295 296 296-2 297
297-2 299 301 301-2 302 303 304 305 306 310 312 318 318-3 365 458""".split()


class Trial(Procedure):
    knowledge_id = "kr.criminal.trial"
    title = "공판절차 및 피고인의 방어권"
    statutes = {k: _article(k) for k in ARTICLES}
    statutes["jury-43"] = (
        "국민의 형사재판 참여에 관한 법률 제43조",
        "https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290679",
    )
    precedents = {
        COUNSEL: "별건 구금과 필요적 변호사건의 심리",
        CROSS: "일시 퇴정·반대신문 기회와 하자 치유",
    }


def _preparation(f):
    if "opinion" in f.data:
        f.period(
            "opinion",
            "공소장 부본 송달 후 7일 내 의견서 제출 여부와 진술거부 시 처리를 확인했는가?",
            "266-2",
            days=7,
        )
    mode = f.choice("mode", "written hearing", "서면 준비인가, 공판준비기일이 지정됐는가?", "266-5")
    if f.flag("after_first", "첫 공판기일 후의 준비절차인가?", "266-15", False):
        f.flag("needed", "쟁점과 증거 정리에 필요한 절차인가?", "266-15")
    if mode == "written":
        f.flag("briefs", "주장과 입증취지를 담은 서면 제출 및 송달 절차를 확인했는가?", "266-6")
    elif mode == "hearing":
        f.flag("designation", "기일 지정 전 의견 청취, 공개 원칙과 예외를 확인했는가?", "266-7")
        f.flag("notice", "검사·피고인·변호인에게 일시를 통지했는가?", "266-8")
        f.flag("prosecutor", "검사가 출석했는가?", "266-8")
        if f.flag("represented", "준비기일 지정 당시 변호인이 있었는가?", "266-8", False) is False:
            f.flag("appointed", "법원이 직권으로 변호인을 선정했는가?", "266-8")
        f.flag("counsel", "준비기일에 변호인이 출석했는가?", "266-8")
        present = f.flag("present", "피고인이 소환 또는 자진 출석했는가?", "266-8", False)
        if present:
            f.flag("silence", "출석한 피고인에게 진술거부권을 고지했는가?", "266-8")
        elif present is False:
            f.flag("not_summoned", "피고인이 소환받지 않은 경우인가?", "266-8")
    f.flag("issues", "쟁점·증거와 조사 순서 등을 정리했는가?", "266-9")
    closed = f.flag("closed", "공판준비절차가 종결되었는가?", "266-12", False)
    f.findings["closed"] = closed
    if closed:
        f.flag("ground", "정리 완료, 3개월 경과, 불출석 등 종결 사유를 확인했는가?", "266-12")
        if mode == "hearing":
            f.flag("confirmed", "정리 결과를 고지하고 이의 유무를 확인했는가?", "266-10")
    elif closed is False:
        f.flag("continuation", "미종결 요건이나 계속할 상당한 이유가 있는가?", "266-12")


def _hours(f):
    # Compare exact instants, not truncated calendar dates. Record a threshold for review.
    def instant(key):
        raw = f.data.pop(key, None)
        if raw is None:
            return None
        if not isinstance(raw, str) or "T" not in raw:
            raise ValueError(key)
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None or dt.astimezone(KST).date() > f.when:
            raise ValueError(key)
        return dt.astimezone(KST)

    received, checked = instant("received"), instant("checked")
    f.check(
        "timestamps",
        "접수 및 미통지 확인 시각에 시간대가 명시됐는가?",
        True if received and checked else None,
        "266-3",
    )
    if not received or not checked:
        return None
    if checked < received:
        raise ValueError("response checked before receipt")
    boundary = received + timedelta(hours=48)
    f.periods["notice"] = dict(
        received=received.isoformat(), checked=checked.isoformat(), boundary=boundary.isoformat()
    )
    if checked == boundary:
        f.hold = "boundary_review"
        f.notes.append("48시간 경계에서 실제 통지 도달 시각과 기간 계산을 확인한다.")
        return None
    return checked > boundary


def _disclosure(f):
    side = f.choice(
        "requester", "defendant counsel prosecutor", "서류등을 신청한 사람은 누구인가?", "266-3"
    )
    if side == "unknown":
        return
    reverse = side == "prosecutor"
    basis = "266-11" if reverse else "266-3"
    item = f.choice("item", "list material", "사건 서류등의 목록인가, 개별 자료인가?", basis)
    if reverse:
        f.flag(
            "defense_claim",
            "공판기일·공판준비절차에서 피고인 측의 법률상·사실상 주장이 있었는가?",
            basis,
        )
        if item == "list":
            f.hold = "reciprocal_scope_review"
        f.flag("in_scope", "제266조의11에 열거된 서류등에 해당하는가?", basis)
    else:
        if side == "defendant":
            represented = f.flag("represented", "신청 당시 변호인이 있었는가?", basis, False)
            method = f.choice(
                "method", "inspect copy delivery", "열람·등사·서면 교부 중 어느 신청인가?", basis
            )
            if represented and method in ("copy", "delivery"):
                f.risks.append("inspection_only")
        if item == "material":
            f.flag("in_scope", "공소사실 인정 또는 양형에 영향을 미칠 법정 대상인가?", basis)
        f.refs.append("266-16")
        f.notes.append("열람·등사 사본의 사용 목적 및 제3자 제공 제한을 별도로 확인한다.")
    response = f.choice(
        "response",
        "granted refused" if reverse else "granted refused restricted silent",
        "요구에 대한 처리 결과는 무엇인가?",
        basis,
    )
    if response in ("granted", "unknown"):
        return
    if response == "silent":
        f.refs.append("66")
        passed = _hours(f)
        f.findings["elapsed_48h"] = passed
        if passed is not True:
            if passed is False:
                f.hold = "await_notice"
            return
    elif reverse:
        refused = f.flag("prior_refusal", "검사가 선행 개시 신청을 거부했는가?", basis, False)
        if refused:
            rejected = f.flag(
                "prior_denied", "법원이 피고인 측의 선행 신청을 기각했는가?", basis, False
            )
            if rejected is False:
                f.findings["reciprocal_refusal"] = "review_available"
    else:
        if item == "list" and response == "refused":
            f.risks.append("list_refusal")
        else:
            f.flag("reason", "증인 보호·증거인멸 염려 등 구체적이고 상당한 이유가 있는가?", basis)
        f.flag("written", "거부·제한 이유를 지체 없이 서면 통지했는가?", basis)
    f.refs.append("266-4")
    court = f.choice(
        "court",
        "not_requested pending denied ordered",
        "법원에 허용을 신청했는가? 결정 결과는 무엇인가?",
        "266-4",
    )
    if court in ("not_requested", "pending"):
        f.hold = "disclosure_motion_review" if court == "not_requested" else "pending_order"
    if court == "ordered":
        f.flag("heard", "상대방 의견 기회, 범위 및 이익형량을 확인했는가?", "266-4")
        if f.flag("complied", "법원의 결정을 지체 없이 이행했는가?", "266-4") is False:
            f.findings["restricted_party"] = "defense" if reverse else "prosecutor"
            f.hold = "application_restriction"
            f.notes.append(
                "해당 증인·서류등의 증거신청 제한을 검토한다. 다른 증거나 증거능력 전반으로 확대하지 않는다."
            )


MANDATORY = {
    "detained",
    "other_detention",
    "serving",
    "minor",
    "senior",
    "hearing_speech",
    "mental",
    "serious",
}


def _defense(f):
    grounds = f.data.pop("grounds", None)
    if grounds is not None and (
        not isinstance(grounds, list)
        or not all(isinstance(g, str) and g in MANDATORY for g in grounds)
    ):
        raise ValueError("defense.grounds")
    f.check(
        "grounds",
        "구금·미성년·70세 이상·청각 및 언어 장애·심신장애 의심·중형 등 제33조 제1항 사유를 확인했는가?",
        True if grounds is not None else None,
        "33",
    )
    f.findings["grounds"] = grounds
    f.refs.append(COUNSEL)
    appointment = f.choice(
        "appointment",
        "private mandatory poverty protective none",
        "사선·직권·청구·권리보호 선정 중 어디에 해당하는가?",
        "33",
    )
    if appointment == "private":
        f.flag("authority", "선임권자·선임 방식과 효력이 확인되는가?", "32")
        f.refs.extend(["30", "31"])
    if appointment == "mandatory" and grounds == []:
        raise ValueError("mandatory appointment without a ground")
    if appointment in ("poverty", "none") and not grounds:
        requested = f.flag(
            "poverty_requested",
            "빈곤 등 선임 곤란과 피고인의 선정 청구가 모두 있는가?",
            "33",
            False,
        )
        if appointment == "poverty" and requested is False:
            f.risks.append("appointment_basis")
        if appointment == "none" and requested:
            f.risks.append("unmet_request")
    if appointment in ("protective", "none") and not grounds:
        needed = f.flag(
            "protection_needed", "나이·지능·교육 정도 등으로 권리보호에 필요한가?", "33", False
        )
        if needed:
            opposed = f.flag("opposed", "피고인이 명시적으로 반대했는가?", "33", False)
            if opposed is not None and opposed == (appointment == "protective"):
                f.risks.append("protection_conflict")
        elif needed is False and appointment == "protective":
            f.risks.append("appointment_basis")
    if appointment == "none" and grounds:
        f.risks.append("appointment_missing")
    if appointment not in ("none", "unknown"):
        f.flag("conflict_free", "공동피고인 간 이해충돌을 포함해 독립된 방어가 가능한가?", "33")
    mandatory = bool(grounds) or appointment in ("mandatory", "poverty", "protective")
    f.findings["mandatory"] = (
        True if mandatory else None if grounds is None or appointment == "unknown" else False
    )
    only = f.flag("pronouncement_only", "판결 선고만 하는 기일인가?", "282", False)
    present = f.flag("counsel_present", "본공판에 변호인이 실제로 출석했는가?", "282", False)
    f.findings["counsel_present"] = present
    if present and appointment == "none":
        raise ValueError("present counsel requires appointment")
    if mandatory and only is False and present is False:
        f.refs.append("283")
        f.risks.append("missing_counsel")
        f.hold = "mandatory_defense_review"
        f.notes.append(
            "변호인 없는 심리의 진행 여부, 직권 선정 및 필요한 소송행위의 재실시를 확인한다."
        )


def _attendance(f):
    phase = f.choice(
        "phase",
        "identification hearing pronouncement",
        "인정신문·심리·선고 전용 중 어느 기일인가?",
        "276",
    )
    present = f.flag("present", "피고인이 공판정에 출석했는가?", "276", False)
    if (
        f.flag("prosecutor", "검사가 출석했는가?", "278", False) is False
        and phase != "pronouncement"
    ):
        f.flag("twice_notified", "검사가 기일 통지를 2회 이상 받고도 불출석했는가?", "278")
    f.findings["present"] = present
    if present is not False:
        return
    mode = f.choice(
        "exception",
        "none petty clear permission summary refusal appeal formal special",
        "피고인 불출석의 법적 근거는 무엇인가?",
        "277",
    )
    if mode == "none":
        f.risks.append("absence")
    if mode == "petty":
        f.flag("minor_penalty", "다액 500만원 이하 벌금 또는 과료에 해당하는가?", "277")
    if mode == "clear":
        f.flag("dismissal_clear", "공소기각 또는 면소 재판이 명백한가?", "277")
    if mode == "permission":
        f.flag("eligible", "장기 3년 이하 징역·금고, 다액 500만원 초과 벌금 또는 구류인가?", "277")
        f.flag("permitted", "신청에 따라 권리보호에 지장이 없어 법원이 허가했는가?", "277")
        if phase in ("identification", "pronouncement"):
            f.risks.append("personal_appearance")
    if mode == "summary":
        f.flag("sole_request", "피고인만 약식명령에 대한 정식재판을 청구했는가?", "277")
        if phase != "pronouncement":
            f.risks.append("not_pronouncement")
    if mode == "refusal":
        f.flag("detained", "구속된 피고인이 정당한 사유 없이 출석을 거부했는가?", "277-2")
        f.flag("transport", "인치가 불가능하거나 현저히 곤란한가?", "277-2")
        f.flag("heard", "출석한 검사·변호인의 의견을 들었는가?", "277-2")
    if mode in ("appeal", "formal"):
        if mode == "formal":
            f.flag("requested_trial", "정식재판을 청구한 피고인이 불출석했는가?", "458")
        f.flag("resummoned", "첫 불출석 후 새 기일을 정하고 적법하게 소환했는가?", "365")
        f.flag("unjustified", "다시 정한 기일에도 정당한 사유 없이 불출석했는가?", "365")
    if mode == "special":
        f.hold = "special_absence_review"
    if "representative" in f.data:
        f.findings["representative"] = f.flag(
            "representative", "대리인이 출정했는가?", "318", False
        )


def _hearing(f):
    if f.flag("first", "첫 공판기일인가?", "269", False):
        f.flag("summons", "소환장 송달 후 5일 이상 유예했거나 피고인의 이의가 없었는가?", "269")
        f.flag("copy", "공소장 부본의 송달과 방어 준비 기간이 확보되었는가?", "266")
    f.flag("silence", "인정신문 전 피고인의 전부·개별 진술거부권을 고지했는가?", "283-2")
    f.flag("identity", "인정신문으로 피고인을 확인했는가?", "284")
    f.flag("opening", "검사의 모두진술과 피고인의 진술 또는 진술거부 기회가 보장됐는가?", "286")
    f.refs.extend(["285", "287"])
    if f.flag("questioned", "검사 또는 변호인이 피고인을 신문했는가?", "296-2", False):
        if f.flag("after_exam", "증거조사를 마친 뒤인가?", "296-2", False) is False:
            f.flag(
                "early_permission", "재판장이 필요성을 인정해 앞당긴 신문을 허가했는가?", "296-2"
            )
    if f.flag("closing", "변론을 종결했는가?", "302", False):
        f.flag("prosecution_opinion", "검사 의견 또는 제278조 관련 간주 요건이 확인됐는가?", "302")
        f.flag(
            "final_words",
            "검사의 의견 뒤 피고인과 변호인에게 최종 의견을 진술할 기회를 주었는가?",
            "303",
        )
    if "minutes" in f.data:
        f.flag("minutes", "공판조서의 기재와 공판기일 소송절차의 증명 범위를 확인했는가?", "56")
        f.refs.append("51")


def _continuity(f):
    reason = f.choice(
        "reason",
        "none illness incapacity",
        "질병으로 인한 출정 불능 또는 의사결정 능력 상실인가?",
        "306",
    )
    if reason in ("illness", "incapacity"):
        exception = f.choice(
            "exception",
            "none clear representative",
            "명백한 유리한 재판 또는 제277조의 대리 출정 가능 사유가 있는가?",
            "306",
        )
        if exception == "none":
            f.flag("consulted", "검사·변호인 및 의사의 의견을 들었는가?", "306")
            f.flag("stayed", "법원의 정지 결정과 정지 기간이 확인되는가?", "306")
            if f.flag("recovered", "정지 사유가 해소됐는가?", "306", False) is not True:
                f.hold = "suspension_review"
        if exception == "clear":
            f.flag("clear_result", "무죄·면소·형 면제·공소기각이 명백한가?", "306")
        if exception == "representative":
            f.flag("proxy_allowed", "제277조에 따라 대리인이 출정할 수 있는가?", "277")
    if f.flag("judge_changed", "공판 개정 후 판사가 바뀌었는가?", "301", False):
        if f.flag("pronouncement_only", "판결 선고만 하는 경우인가?", "301", False) is False:
            f.flag("renewed", "판사 경질에 따른 공판절차 갱신이 있었는가?", "301")
    if "reopened" in f.data:
        f.flag("reopened", "종결한 변론의 재개 필요성과 결정을 확인했는가?", "305")


def _simplified(f):
    state = f.choice(
        "state", "ordinary active cancelled", "법원의 간이공판 결정과 취소 여부는?", "286-2"
    )
    if state not in ("active", "cancelled"):
        return
    if f.flag("jury", "국민참여재판으로 진행하는가?", "jury-43", False):
        f.risks.append("jury_exclusion")
        f.hold = "jury_exclusion_review"
    f.flag("court_confession", "피고인이 공판정에서 해당 공소사실을 자백했는가?", "286-2")
    f.flag("same_count", "결정의 범위가 자백한 공소사실에 한정됐는가?", "286-2")
    reason = f.flag(
        "cancellation_ground",
        "자백의 신빙성 결여 또는 간이 심판의 현저한 부당성이 있는가?",
        "286-3",
        False,
    )
    if state == "cancelled":
        f.flag("heard", "취소 전에 검사의 의견을 들었는가?", "286-3")
        if f.flag("renewed", "취소 후 공판절차를 갱신했는가?", "301-2", False) is False:
            f.flag("renewal_unopposed", "검사·피고인·변호인 모두 미갱신에 이의가 없는가?", "301-2")
        if reason is False:
            f.hold = "cancellation_review"
        return
    if reason:
        f.hold = "cancellation_review"
    f.refs.extend(["297-2", "310", "318-3"])
    f.notes.append(
        "증거조사 특례와 증거동의 간주를 구분한다. 자백의 임의성과 보강증거는 별도로 확인한다."
    )
    if "covered" in f.data or "no_objection" in f.data:
        for key, prompt in (
            ("covered", "제310조의2·제312~314조·제316조에 속하는 자료인가?"),
            ("no_objection", "검사·피고인·변호인 모두 이 자료의 증거 사용에 이의가 없는가?"),
        ):
            value = f.flag(key, prompt, "318-3", False)
            f.findings[key] = value
            if value is False:
                f.notes.append("이 자료는 간주 경로를 벗어나므로 독립된 증거 근거를 검토한다.")


def _examination(f, simplified, restriction, links):
    by = f.choice(
        "by", "prosecutor defense court", "당사자의 신청인가, 법원의 직권조사인가?", "295"
    )
    if by in ("prosecutor", "defense"):
        if restriction == by:
            f.risks.append("disclosure_order")
            f.refs.append("266-4")
            links.append("disclosure -> examination.application")
        if f.flag("late", "공판준비기일에 미신청한 증거를 종결 후 신청했는가?", "266-13", False):
            delay, excuse = f.read("no_substantial_delay"), f.read("excused")
            value = True if True in (delay, excuse) else None if None in (delay, excuse) else False
            f.check(
                "late_exception",
                "현저한 지연이 없거나 부득이한 사유를 소명했는가?",
                value,
                "266-13",
            )
        if f.flag(
            "intentional_delay", "고의로 뒤늦게 신청해 공판 완결을 지연시켰는가?", "294", False
        ):
            f.notes.append("법원은 결정으로 각하할 수 있다. 신청 시점만으로 각하하지 않는다.")
            f.hold = "delay_review"
        f.flag("decided", "증거신청에 대한 법원의 결정이 있었는가?", "295")
    elif by == "court":
        f.refs.append("266-13")
        f.notes.append("공판준비기일 종결 후의 당사자 신청 제한과 법원의 직권조사를 구분한다.")
    examined = f.flag("examined", "실제로 조사한 자료인가?", "295", False)
    f.findings["examined"] = examined
    if examined:
        if simplified:
            f.flag(
                "appropriate", "간이공판에서 법원이 상당하다고 인정한 방법으로 조사했는가?", "297-2"
            )
        else:
            f.refs.extend(["290", "291", "292", "292-2"])
            f.flag("order", "검사·피고인 측·직권 순서 또는 적법한 순서 변경을 확인했는가?", "291-2")
            f.flag(
                "method", "개별 지시·설명, 낭독·요지 고지 또는 제시 등 자료별 방법이 맞는가?", "292"
            )
            f.flag(
                "response", "각 조사 결과에 대한 의견을 묻고 추가 증거신청권을 고지했는가?", "293"
            )
    if f.flag("objection", "증거조사에 이의신청이 있었는가?", "296", False):
        f.flag("ruled", "이의신청에 대해 법원이 결정했는가?", "296")


def _witness(f, simplified):
    f.flag("notice", "참여 기회와 시일·장소의 사전 통지 또는 명시적 불참 의사가 확인되는가?", "163")
    f.flag("oath", "선서 또는 법정 예외를 확인했는가?", "156")
    f.refs.extend(["146", "159"])
    privilege = f.choice(
        "privilege",
        "none incrimination professional",
        "자기·친족 등 형사책임 위험 또는 업무상 비밀이 있는가?",
        "148",
    )
    if privilege in ("incrimination", "professional"):
        f.flag("warned", "신문 전에 증언거부권을 설명했는가?", "160")
        if privilege == "professional":
            f.flag(
                "secrecy",
                "법정 직역·업무상 위탁·비밀 및 승낙·중대한 공익 예외를 검토했는가?",
                "149",
            )
        if f.flag("refused", "증언을 거부했는가?", "150", False):
            f.flag("explained", "거부 사유를 소명했는가?", "150")
            f.hold = "privilege_review"
    mode = f.choice(
        "mode",
        "open video screen removal",
        "대면·중계·가림·피고인 일시 퇴정 중 어느 방식인가?",
        "163",
    )
    if mode in ("video", "screen"):
        f.flag("protection", "해당 방식의 대상과 법정 사유 및 의견 청취를 확인했는가?", "165-2")
    if simplified:
        f.refs.append("297-2")
    else:
        f.flag("order", "주신문·반대신문 순서나 재판장의 변경·직권신문 근거를 확인했는가?", "161-2")
    if mode == "removal":
        f.refs.append(CROSS)
        if simplified:
            f.hold = "separate_basis_review"
            f.notes.append("간이공판에서 제297조를 바로 적용하지 않고 퇴정 근거를 별도로 확인한다.")
        else:
            f.flag("necessity", "면전에서 충분히 진술할 수 없어 재판장이 퇴정시켰는가?", "297")
            f.flag("restored", "신문 후 입정시켜 법원사무관등이 진술의 요지를 알렸는가?", "297")
    cross = f.flag("cross", "피고인 측에 실질적인 반대신문 기회가 있었는가?", "163")
    f.findings["cross"] = cross
    if cross is False:
        f.refs.append(CROSS)
        f.hold = "cross_review"
        f.notes.append("후속 기일의 재신문 기회와 명시적 책문권 포기 등 치유 사정은 개별 검토한다.")


STAGES = {
    "preparation": _preparation,
    "disclosure": _disclosure,
    "defense": _defense,
    "attendance": _attendance,
    "hearing": _hearing,
    "continuity": _continuity,
    "simplified": _simplified,
    "examination": _examination,
    "witness": _witness,
}


def _share(obj, key, value, link, links):
    if value is None:
        return obj
    old = getattr(obj, key)
    if old is not None and old != "unknown" and old != value:
        raise ValueError("conflicting facts: " + link)
    links.append(link)
    return replace(obj, **{key: value})


def _evidence(screens, stmt, report, use, links):
    simple = screens.get("simplified")
    attendance = screens.get("attendance")
    witness = screens.get("witness")
    consent = use.consent if use else None
    if simple and simple.findings["state"] != "unknown":
        active = simple.findings["state"] == "active" and simple.route == "criteria_review"
        if simple.findings["state"] == "active" and not active:
            # An order asserted on an unresolved route does not establish deemed consent.
            if consent and consent.mode == "simplified" and consent.simplified_order is True:
                consent = replace(consent, simplified_order=None)
                links.append("simplified unresolved -> agreement.order deferred")
            active = None
        if stmt and active is not None:
            stmt = _share(
                stmt,
                "procedure",
                "simplified_trial" if active else "trial",
                "simplified -> confession.procedure",
                links,
            )
        if consent and consent.mode == "simplified":
            consent = _share(
                consent, "simplified_order", active, "simplified -> agreement.order", links
            )
            for k, target in (
                ("covered", "covered_by_special_rule"),
                ("no_objection", "no_objection"),
            ):
                consent = _share(
                    consent, target, simple.findings.get(k), "simplified -> agreement." + k, links
                )
    if attendance and consent and consent.mode == "absence":
        a = attendance.findings
        if a["present"] is not None:
            consent = _share(
                consent, "accused_absent", not a["present"], "attendance -> agreement.absent", links
            )
        counsel = screens.get("defense")
        present = counsel.findings["counsel_present"] if counsel else None
        proxy = a.get("representative")
        alone = (
            False
            if True in (present, proxy)
            else True if present is False and proxy is False else None
        )
        consent = _share(
            consent,
            "unrepresented_at_hearing",
            alone,
            "attendance -> agreement.representation",
            links,
        )
        if a.get("exception") == "none":
            consent = _share(
                consent, "absence_permitted", False, "attendance -> agreement.permission", links
            )
    if (
        witness
        and report
        and report.original == "other"
        and report.form in {"police_record", "document", "record_of_oral"}
    ):
        report = _share(
            report,
            "cross_opportunity",
            witness.findings["cross"],
            "witness -> hearsay.cross",
            links,
        )
    if use and "examination" in screens:
        use = _share(
            use,
            "examined",
            screens["examination"].findings["examined"],
            "examination -> agreement.examined",
            links,
        )
    if consent:
        use = replace(use, consent=consent)
    return stmt, report, use


def review(raw, as_of, prosecution, stmt, report, use, links):
    if (
        not isinstance(raw, dict)
        or not raw
        or set(raw) - STAGES.keys()
        or not all(isinstance(v, dict) for v in raw.values())
    ):
        raise ValueError("provide named trial stage objects")
    if not as_of or not EFFECTIVE <= as_of <= CHECKED:
        return (
            {
                k: Trial(as_of, k, "date_review", (), (), ("기준일 검토 필요",), (), {}, {})
                for k in raw
            },
            stmt,
            report,
            use,
        )
    inputs = {k: v.copy() for k, v in raw.items()}
    phase = inputs.get("attendance", {}).get("phase")
    for name in ("defense", "continuity"):
        if (
            phase in ("identification", "pronouncement", "hearing")
            and name in inputs
            and (name == "defense" or inputs[name].get("judge_changed") is True)
        ):
            only = phase == "pronouncement"
            previous = inputs[name].get("pronouncement_only")
            if previous is not None and previous is not only:
                raise ValueError("conflicting trial phase")
            inputs[name]["pronouncement_only"] = only
            links.append("attendance.phase -> " + name)
    only = phase == "pronouncement" or any(
        inputs.get(k, {}).get("pronouncement_only") is True for k in ("defense", "continuity")
    )
    if only and {"hearing", "examination", "witness"}.intersection(inputs):
        raise ValueError("separate pronouncement from examination")
    if (
        inputs.get("attendance", {}).get("present") is False
        and inputs.get("witness", {}).get("mode") == "removal"
    ):
        raise ValueError("separate absence from temporary removal")
    if "hearing" in inputs and inputs["hearing"].get("first") is True:
        served = prosecution.get("charge", {}).get("served")
        if served is not None:
            previous = inputs["hearing"].get("copy")
            if previous is not None and previous is not served:
                raise ValueError("conflicting indictment service")
            inputs["hearing"]["copy"] = served
            links.append("charge.served -> hearing.copy")
    screens = {}
    simple = False
    for name, fn in STAGES.items():
        if name not in inputs:
            continue
        f = _Facts(name, inputs[name], as_of)
        if name == "examination":
            restriction = (
                screens["disclosure"].findings.get("restricted_party")
                if "disclosure" in screens
                else None
            )
            if (
                f.data.get("late") is True
                and "preparation" in screens
                and screens["preparation"].findings["closed"] is False
            ):
                raise ValueError("preparation not closed")
            fn(f, simple, restriction, links)
            if f.findings["examined"] is False and (
                stmt or report or (use and use.purpose == "proof")
            ):
                f.hold = "unexamined_review"
                f.notes.append("미조사 자료의 증거사용과 보강자료 결합을 유보한다.")
        elif name == "witness":
            fn(f, simple)
        else:
            fn(f)
        screens[name] = f.finish(Trial)
        if name == "simplified":
            # Review the procedure actually used. Upstream risk still blocks consent and corroboration.
            simple = f.findings["state"] == "active"
    return screens, *_evidence(screens, stmt, report, use, links)
