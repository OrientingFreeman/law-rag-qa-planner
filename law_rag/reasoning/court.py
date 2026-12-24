"""Court, venue, impartiality and participant review for a single criminal proceeding."""

from .custody import _article
from .evidence_review import EFFECTIVE
from .prosecution import CHECKED, Procedure, _Facts

ARTICLES = """1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 16-2 17 18 19 20 21 22 23 24 25
26 27 28 29 30 31 32 33 66 146 148 156 160 184 246 248 254 266 279-5 298 300 310 312 319 320
327 328 361-5 364-2 392 416 448 452 453""".split()
ORG = "courts-32"
PEN_URL = "https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290007"
PRIOR = "2011도17"
DELAY = "2001모2"
NAME = "97도2215"
TOGETHER = "2024도163"


class Court(Procedure):
    knowledge_id = "kr.criminal.court"
    title = "관할·재판 공정성·소송주체 검토"
    statutes = {
        **{n: _article(n) for n in ARTICLES},
        ORG: (
            "법원조직법 제32조",
            "https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1032346419",
        ),
        **{f"prosecution-{n}": (f"공소청법 제{n}조", PEN_URL) for n in (4, 5, 7, 8, 9)},
        "procedure-rule-15": (
            "형사소송규칙 제15조",
            "https://www.law.go.kr/법령/형사소송규칙/제15조",
        ),
    }
    precedents = {
        "2011도12927": "기소 당시 현재지와 적법한 강제",
        "97도2463": "항소심 공소장변경에 따른 고등법원 이송",
        "2009도6946": "지방법원 항소부에 계속 중 치료감호 청구",
        "2010도13583": "통역인의 증인 관여와 사실혼 구별",
        PRIOR: "약식명령을 한 판사의 정식재판 항소심판결 관여",
        "71도974": "기소 전 증거보전 증인신문과 전심재판",
        DELAY: "기피 사유의 객관성 및 소송지연 판단",
        "2002도4893": "기피에 따른 소송정지와 판결 선고",
        NAME: "성명모용과 피모용자의 형식적 소송계속",
        "2005도7601": "공동피고인인 절도범과 장물범의 증인 지위",
        TOGETHER: "공범인 공동피고인의 절차 분리와 증인적격",
        "2014도13797": "이해가 대립하는 공동피고인과 동일 국선변호인",
    }


def _jurisdiction(f):
    power = f.choice(
        "power",
        "ordinary military none",
        "일반법원·군사법원의 재판권 또는 재판권 부재 중 어디에 해당하는가?",
        "1",
    )
    f.refs.append("2")
    f.notes.append("관할위반만으로 이미 한 소송행위의 효력이 사라지지 않는다.")
    if power == "military":
        f.refs.append("16-2")
        f.hold = "military_transfer_review"
        f.findings["destination"] = "same_level_military"
        f.notes.append("실제 군사법원의 재판권을 확인한다. 군인 신분만으로 결정하지 않는다.")
        return
    if power == "none":
        f.refs.append("327")
        f.findings["ruling"] = "no_jurisdiction"
        f.hold = "judicial_power_review"
        return
    if power == "unknown":
        return
    bench = f.choice("bench", "single panel", "기소된 제1심 재판부가 단독인가, 합의부인가?", ORG)
    basis = f.choice(
        "basis",
        "ordinary serious assigned special joint challenge",
        "법정형·재정합의·특별법 또는 제3호와 동시 심판할 공범사건·지법판사 제척기피를 확인했는가?",
        ORG,
    )
    expected = None
    if basis == "serious":
        f.notes.append("사형·무기 또는 단기 1년 이상 징역·금고에 해당하는 법정형인지 확인한다.")
        exception = f.flag(
            "excepted", "법원조직법 제32조 제1항 제3호 단서에 해당하는가?", ORG, False
        )
        if exception is not None:
            expected = "single" if exception else "panel"
    elif basis != "unknown":
        expected = "single" if basis == "ordinary" else "panel"
    f.findings["expected_bench"] = expected
    if expected and bench != "unknown" and expected != bench:
        f.refs.append("319")
        f.hold = "subject_matter_review"
        f.notes.append("관할위반판결에 앞서 재정합의·이송 등 특별한 처리 근거를 확인한다.")
    venue = f.choice(
        "venue",
        "crime domicile residence present ship aircraft related none",
        "범죄지·주소·거소·현재지 또는 특별 연결점은?",
        "4",
    )
    if venue == "present":
        f.flag("at_charge", "기소 당시의 현재지인가?", "2011도12927")
        if f.flag("forced", "강제에 의한 현재지인가?", "2011도12927", False):
            f.flag("lawful", "강제에 적법한 근거와 절차가 있었는가?", "2011도12927")
    if venue in ("ship", "aircraft"):
        f.flag("korean_abroad", "국외에 있는 대한민국 선박 또는 항공기 내 범죄인가?", "4")
        f.flag("port", "선적지·범죄 후 선착지 또는 항공기에 준하는 장소인가?", "4")
    if venue == "related":
        f.flag("anchor", "관할 있는 다른 사건과 제11조의 관련성이 있는가?", "5")
        f.refs.append("11")
    if venue == "none":
        f.refs.extend(["319", "320"])
        objection = f.choice(
            "objection",
            "before after absent",
            "피고인이 피고사건에 대한 진술 전에 관할위반을 신청했는가?",
            "320",
        )
        if objection != "unknown":
            f.findings["territorial_objection_timely"] = objection == "before"
            if objection == "before":
                f.hold = f.hold or "territorial_review"
            else:
                f.notes.append("적시 신청이 없어 토지관할 위반만으로는 관할위반을 선고하지 못한다.")


def _joinder(f):
    relation = f.choice(
        "relation",
        "identical one_person joint same_place accessory unrelated",
        "동일사건인가, 제11조의 관련사건인가?",
        "11",
    )
    if relation in ("unknown", "unrelated"):
        if relation == "unrelated":
            f.hold = "no_related_basis"
        return
    courts = f.choice(
        "courts",
        "same different_level different_place",
        "같은 법원, 사물관할 차이, 같은 사물관할의 다른 법원 중 어느 경우인가?",
        "1",
    )
    if courts == "unknown":
        return
    if relation == "identical":
        if courts == "same":
            f.findings["ruling"] = "duplicate"
            f.refs.append("327")
        elif courts == "different_level":
            bench = f.choice(
                "bench", "single panel", "현재 검토하는 법원이 합의부인가, 단독인가?", "12"
            )
            f.findings["priority"] = "panel"
            if bench == "single":
                f.findings["ruling"] = "competing_courts"
        else:
            first = f.flag("first", "현재 법원이 먼저 공소를 받았는가?", "13", False)
            later = f.flag(
                "later_designated",
                "공통 직근 상급법원이 신청에 따라 후소 법원을 지정했는가?",
                "13",
                False,
            )
            if later is not None:
                f.findings["priority"] = "later" if later else "first"
                if first is not None and first == later:
                    f.findings["ruling"] = "competing_courts"
        if "ruling" in f.findings:
            if courts != "same":
                f.refs.append("328")
            f.hold = "concurrent_case_review"
        return
    f.findings["related_number"] = ["one_person", "joint", "same_place", "accessory"].index(
        relation
    ) + 1
    f.notes.append(
        "동시·동소, 범인은닉·증거인멸·위증·허위감정통역·장물과 본범 등 관련 근거를 실제 사실과 대조한다."
    )
    if courts == "different_place":
        pending = f.flag("separately_pending", "서로 다른 법원에 이미 계속되었는가?", "6", False)
        if pending:
            f.flag("application", "검사 또는 피고인이 신청했는가?", "6")
            f.flag("common_superior", "공통 직근 상급법원의 결정이 있는가?", "6")
            f.findings["route"] = "superior_decision"
        elif pending is False:
            f.refs.append("5")
            f.findings["route"] = "related_venue"
    elif courts == "different_level":
        f.refs.extend(["9", "10"])
        f.notes.append("합의부의 병합관할과 단독판사에게 결정으로 이송할 수 있는 경우를 확인한다.")
        level = f.choice(
            "level", "first appeal", "단독·합의부 사이의 제1심 사건인가, 항소사건인가?", "10"
        )
        if level == "appeal":
            f.hold = "appellate_joinder_review"
            f.notes.append("지방법원 항소부와 고등법원의 심급 및 병합 근거를 별도 대조한다.")
        elif level == "first":
            pending = f.flag(
                "separately_pending", "합의부와 단독에 각각 계속되었는가?", "10", False
            )
            if pending is not None:
                f.findings["route"] = "panel_decision" if pending else "panel_jurisdiction"
    else:
        f.refs.extend(["7", "300"])
        f.notes.append("병합심리 필요성과 분리·이송 결정을 확인한다.")


def _allocation(f):
    action = f.choice(
        "action",
        "designation relocation current_place amendment treatment outside",
        "관할지정·이전, 직권이송, 공소장변경 또는 관할 밖 집무 중 무엇인가?",
        "1",
    )
    if action in ("designation", "relocation"):
        designation = action == "designation"
        ref = "14" if designation else "15"
        actor = f.choice("actor", "prosecutor accused other", "신청인은 누구인가?", ref)
        if actor != "unknown":
            f.check(
                "authority",
                "법정 신청권자가 신청했는가?",
                actor == "prosecutor" or (not designation and actor == "accused"),
                ref,
            )
        f.flag(
            "reason",
            (
                "관할 불명 또는 관할위반 확정 후 다른 법원이 없는가?"
                if designation
                else "재판권 행사 불능 또는 공평 유지 곤란 사유가 있는가?"
            ),
            ref,
        )
        f.flag(
            "superior",
            "관계 제1심법원에 공통되는 직근 상급법원인가?" if designation else "직근 상급법원인가?",
            ref,
        )
        f.flag("written", "사유를 적은 신청서를 제출했는가?", "16")
        if f.flag("charged", "기소 후 신청인가?", "16", False):
            f.flag("notified", "공소를 접수한 법원에 즉시 알렸는가?", "16")
    elif action == "current_place":
        f.flag("outside", "피고인이 관할구역 밖에 현재하는가?", "8")
        f.flag("special", "특별한 사정과 현재지 관할 동급 법원으로의 이송결정이 있는가?", "8")
    elif action == "outside":
        f.flag("necessary", "사실 발견을 위해 필요하거나 긴급한 직무인가?", "3")
    elif action == "treatment":
        f.flag(
            "district_appeal",
            "단독사건 항소가 지방법원 합의부에 계속 중 치료감호가 청구되었는가?",
            "2009도6946",
        )
        f.hold = "treatment_review"
        f.notes.append("피고사건과 치료감호사건의 고등법원 관할을 함께 확인한다.")
    elif action == "amendment":
        f.refs.append("298")
        level = f.choice("level", "first appeal", "공소장변경이 허가된 심급은?", "8")
        direction = f.choice("direction", "to_panel to_single", "변경 후 사물관할의 방향은?", "8")
        if direction == "to_panel" and level != "unknown":
            f.findings["destination"] = "high_court" if level == "appeal" else "competent_panel"
            f.flag(
                "transferred",
                "관할 법원에 결정으로 이송했는가?",
                "97도2463" if level == "appeal" else "8",
            )
        if direction == "to_single":
            f.notes.append("제8조 제2항의 단독에서 합의부로의 이송 규정을 역으로 적용하지 않는다.")
            f.hold = "retention_review"


# Codes describe the asserted facts, not conclusions supplied by a classifier.
GROUNDS = {
    "victim": 1,
    "relative": 2,
    "legal_agent": 3,
    "witness": 4,
    "expert": 4,
    "victim_agent": 4,
    "defense": 5,
    "accused_agent": 5,
    "assistant": 5,
    "investigator": 6,
    "prior": 7,
    "summary_appeal": 7,
    "firm_recent": 8,
    "organization_recent": 9,
}
CONTEXT = {
    "warrant",
    "preservation",
    "summary_first",
    "de_facto_spouse",
    "election_request",
    "other",
}
ROLES = "judge clerk interpreter specialist"


def _disqualification(f):
    role = f.choice("role", ROLES, "법관·법원사무관등·통역인·전문심리위원 중 누구인가?", "17")
    grounds = f.data.pop("grounds", None)
    if grounds is not None and (
        not isinstance(grounds, list)
        or not all(isinstance(g, str) and g in GROUNDS.keys() | CONTEXT for g in grounds)
    ):
        raise ValueError("invalid exclusion grounds")
    f.check(
        "grounds",
        "사건 관여·관계·퇴직 사실을 확인했는가?",
        True if grounds is not None else None,
        "17",
    )
    facts = set(grounds or [])
    numbers = {GROUNDS[g] for g in facts if g in GROUNDS}
    if role in ("clerk", "interpreter"):
        f.refs.append("25")
        numbers.discard(7)
        f.notes.append("법원사무관등과 통역인에게는 전심 관여 사유를 준용하지 않는다.")
    if role == "specialist":
        f.refs.append("279-5")
        f.notes.append(
            "전문심리위원은 제척·기피 신청 결정 확정 전 참여할 수 없고 의견 진술은 가능하다."
        )
    if role == "interpreter" and "witness" in facts:
        f.refs.append("2010도13583")
        f.notes.append("제척된 통역인을 통한 증인신문조서의 유죄 증거 사용을 별도로 검토한다.")
    if "de_facto_spouse" in facts:
        f.refs.append("2010도13583")
        f.notes.append("피해자와의 사실혼만으로 제2호의 친족관계를 인정하지 않는다.")
    if facts.intersection({"summary_appeal", "summary_first"}):
        f.refs.extend([PRIOR, "448", "453"])
        f.notes.append("약식명령 발부 후 정식재판 제1심과 그 항소심판결 관여를 구분한다.")
    if "preservation" in facts:
        f.refs.extend(["184", "71도974"])
    if facts.intersection({"preservation", "warrant", "election_request"}):
        f.notes.append(
            "기소 전 증거보전 증인신문·수사단계 영장 발부·단순 수사의뢰 자체와 전심재판 관여를 구별한다."
        )
    if numbers.intersection({8, 9}):
        f.notes.append(
            "사건 수임 조직 또는 피고인인 조직과의 관계 및 퇴직 후 2년 미경과를 확인한다."
        )
    excluded = None
    if role != "unknown" and grounds is not None:
        excluded = True if numbers else None if "other" in facts else False
    f.findings.update(
        grounds=sorted(facts) if grounds is not None else None,
        numbers=sorted(numbers),
        excluded=excluded,
    )
    if excluded:
        f.hold = "exclusion_review"
        f.notes.append("법률상 직무집행 배제 사유와 기피신청 유무를 분리한다.")
        if role == "judge" and f.flag(
            "participated", "제척 대상 법관이 제1심판결에 실제로 관여했는가?", "361-5", False
        ):
            f.findings["appeal_ground"] = "361-5.7"
    elif "other" in facts:
        f.hold = "prior_role_review"
        f.notes.append("환송 전·재심대상 판결 등 구체적 심급과 관여 내용을 대조한다.")


def _panel(f):
    formed = f.flag(
        "panel_available", "대상 법관을 제외하고 소속법원 합의부 구성이 가능한가?", "21", False
    )
    if formed is not None:
        f.findings["decider"] = "panel_without_subject" if formed else "immediate_superior"


def _avoidance(f):
    f.refs.extend(["18", "24"])
    role = f.choice("role", "judge clerk interpreter", "회피 의무를 검토할 주체는?", "24")
    if role in ("clerk", "interpreter"):
        f.refs.append("25")
    recognized = f.flag("recognized", "제18조의 사유가 있다고 판단했는가?", "24", False)
    f.findings["mandatory"] = recognized
    if recognized:
        f.flag("written", "소속법원에 서면으로 회피를 신청했는가?", "24")
        _panel(f)


def _recusal(f):
    role = f.choice("role", ROLES, "기피 대상자의 지위는?", "18")
    actor = f.choice("actor", "prosecutor accused defense other", "누가 기피를 신청했는가?", "18")
    if actor == "defense":
        f.flag("consistent", "피고인의 명시적 의사에 반하지 않는가?", "18")
    if actor == "other":
        f.risks.append("standing")
    cause = f.choice("cause", "exclusion bias", "제척 사유 또는 불공평한 재판의 염려인가?", "18")
    if cause == "bias":
        f.flag("objective", "불리한 소송지휘에 대한 불만을 넘어 객관적인 사정이 있는가?", DELAY)
    if cause == "exclusion":
        f.flag("excluded", "제척사유가 확인되는가?", "17")
    if role == "judge":
        seat = f.choice(
            "seat",
            "member single assigned delegated",
            "합의부 구성원·단독·수명·수탁 중 어느 지위인가?",
            "19",
        )
        target = f.choice(
            "target", "court judge", "소속법원 또는 당해 법관 중 어디에 신청했는가?", "19"
        )
        proper = None if "unknown" in (seat, target) else (seat == "member") == (target == "court")
        f.check("proper", "제19조의 신청 상대방이 맞는가?", proper, "19")
    else:
        proper = f.flag("proper", "준용에 따른 신청 관할을 확인했는가?", "19")
    delay = f.flag("delay", "신청 경위 등에 비추어 지연 목적이 명백한가?", DELAY, False)
    written = f.flag("written", "사유를 서면으로 소명했는가?", "19")
    timely = f.period("proof", "신청일부터 3일 이내 소명했는가?", "19", days=3)
    summary = (
        True
        if delay or False in (proper, written, timely)
        else (False if delay is False and all((proper, written, timely)) else None)
    )
    f.refs.extend(["20", "23"])
    f.findings["summary_ground"] = summary
    state = f.choice(
        "state",
        "pending admitted rejected summary_rejected granted",
        "심리 중·이유 인정·일반기각·간이기각·인용 중 어떤 상태인가?",
        "20",
    )
    if state in ("rejected", "summary_rejected"):
        issuer = f.choice(
            "issuer",
            "court presiding assigned other",
            "기각한 주체가 법원(단독 포함)·재판장·수명법관 중 누구인가?",
            "416",
        )
        if issuer == "court":
            f.findings.update(remedy="immediate", automatic_stay=state == "rejected")
        elif issuer in ("presiding", "assigned"):
            f.findings.update(remedy="judge", automatic_stay=False)
            f.notes.append(
                "재판장·수명법관의 기각 재판은 제416조 제1항 제1호의 준항고 경로를 확인한다."
            )
        else:
            f.findings["remedy"] = "unresolved"
            f.hold = "remedy_review"
        if summary is not None and summary != (state == "summary_rejected"):
            f.risks.append("rejection_basis")
    if role == "specialist":
        f.refs.append("279-5")
        f.findings["participation"] = "barred_until_final"
        f.notes.append(
            "결정 확정 전 해당 위원의 참여 제한과 의견 진술을 구별한다. 제22조를 준용하지 않는다."
        )
    elif role != "unknown":
        if role != "judge":
            f.refs.append("25")
            if summary is not None:
                f.findings["decider"] = "affiliated_judge" if summary else "affiliated_court"
        elif summary:
            f.findings["decider"] = "recipient"
        elif summary is False and state != "admitted":
            _panel(f)
        if state == "pending":
            f.refs.append("22")
            if summary:
                f.findings["pause"] = False
            else:
                action = f.choice(
                    "action",
                    "regular urgent pronouncement",
                    "통상 진행·급속 필요·변론종결 후 판결 선고만 하는 경우 중 무엇인가?",
                    "22",
                )
                if action == "pronouncement":
                    f.refs.append("2002도4893")
                if action in ("urgent", "pronouncement"):
                    f.findings["pause"] = False
                else:
                    f.findings["pause"] = (
                        None if action == "unknown" or summary is None else not summary
                    )
                if f.findings["pause"]:
                    f.hold = "stay_review"
                    f.flag(
                        "stopped",
                        "실제로 절차가 정지되었는가? 진행했다면 증거조사의 효력을 별도 검토한다.",
                        "22",
                    )
    if summary is False:
        f.flag("opinion", "지체 없이 의견서를 제출했는가?", "20")
        if state == "admitted":
            f.findings["deemed_granted"] = True
    if summary and state == "admitted":
        f.risks.append("deemed_grant_basis")
    if summary:
        f.hold = "summary_rejection_review"
    elif role == "specialist" and state == "pending":
        f.hold = "participation_review"


def _accused(f):
    kind = f.choice(
        "identity",
        "identified typo impersonation mistaken",
        "표시 착오·성명모용·실제 기소 대상의 착오 중 무엇인가?",
        "254",
    )
    f.refs.append("248")
    if kind == "impersonation":
        f.refs.extend([NAME, "266"])
        f.findings["charged"] = "impersonator"
        f.flag("corrected", "검사가 동일인에 대한 공소장 표시를 정정했는가?", NAME)
        stage = f.choice(
            "stage",
            "trial summary formal final",
            "본안 심리·약식명령 송달·피모용자의 정식재판·확정 여부 중 쟁점은?",
            NAME,
        )
        if stage in ("summary", "formal", "final"):
            f.refs.extend(["452", "453"])
            f.flag("served", "모용자에게 경정된 약식명령이 적법하게 송달되었는가?", NAME)
        if stage == "formal":
            f.flag("heard", "피모용자가 정식재판을 청구하고 심리까지 받았는가?", NAME)
            f.refs.append("327")
            f.notes.append(
                "피모용자의 형식적 소송계속 해소와 공소기각판결 유추적용을 검토한다. 판례 당시 제327조 제2호와 현행 제8호의 대응을 확인한다."
            )
        f.hold = "identity_review"
    if kind == "typo":
        f.flag("same_person", "실질적으로 동일인에 대한 표시 정정에 그치는가?", "254")
    if kind == "mistaken":
        f.hold = "wrong_person_review"
        f.notes.append("기소된 사람과 진범의 불일치는 단순 표시 정정과 구별한다.")


def _representation(f):
    kind = f.choice(
        "kind",
        "incapable corporation assistant",
        "의사무능력·법인 대표·보조인 중 어떤 경우인가?",
        "26",
    )
    if kind == "assistant":
        family = f.choice(
            "actor",
            "family trusted other",
            "법정대리인·배우자·직계친족·형제자매 또는 신뢰관계인인가?",
            "29",
        )
        if family == "trusted":
            f.flag("unavailable", "원칙적 자격자가 없거나 장애 등으로 역할을 할 수 없는가?", "29")
        if family == "other":
            f.risks.append("qualification")
        f.flag("reported", "심급별로 신고했는가?", "29")
        f.flag("consistent", "특칙이 없고 본인의 명시적 의사에 반하지 않는가?", "29")
    elif kind in ("incapable", "corporation"):
        if kind == "incapable":
            if not f.flag(
                "exception", "형법 제9조부터 제11조까지의 적용을 받지 않는 사건인가?", "26"
            ):
                return
        else:
            f.refs.append("27")
            f.notes.append("공동대표인 경우에도 소송행위에서는 각자가 대표한다.")
        if f.flag("available", "대리 또는 대표할 자가 있는가?", "28", False) is False:
            person = f.choice("person", "suspect accused", "피의자 단계인가 피고인 단계인가?", "28")
            actor = f.choice(
                "actor",
                "court prosecutor interested",
                "법원 직권 또는 검사·이해관계인 청구인가?",
                "28",
            )
            if "unknown" not in (person, actor):
                permitted = actor == "prosecutor" or actor == (
                    "court" if person == "accused" else "interested"
                )
                f.check("authority", "특별대리인의 선임 경로가 맞는가?", permitted, "28")
            f.flag(
                "appointed", "법원이 대리·대표할 자가 생길 때까지 특별대리인을 선임했는가?", "28"
            )


def _counsel(f):
    actor = f.choice(
        "actor",
        "self legal spouse direct sibling other",
        "본인·법정대리인·배우자·직계친족·형제자매 중 누구인가?",
        "30",
    )
    if actor != "unknown":
        f.check("standing", "독립적인 선임권이 있는가?", actor != "other", "30")
    if f.flag("lawyer", "변호사인가?", "31", False) is False:
        f.flag("lower", "대법원 이외의 법원인가?", "31")
        f.flag("permission", "특별한 사정에 따른 허가를 받았는가?", "31")
    f.flag("document", "선임권자와 변호인이 연명날인한 서면을 제출했는가?", "32")
    stage = f.choice(
        "stage",
        "current precharge earlier",
        "당해 심급·공소제기 전·이전 심급 중 언제 선임했는가?",
        "32",
    )
    if stage == "precharge":
        f.flag("first", "제1심에서 선임 효력을 원용하는가?", "32")
    if stage == "earlier":
        f.flag("renewed", "당해 심급에서 새로 선임했는가?", "32")


def _codefendant(f):
    issue = f.choice(
        "issue",
        "witness record defense appeal joinder",
        "증인 지위·조서·공동변호·공통 파기사유·병합 중 무엇인가?",
        "300",
    )
    if issue == "witness":
        relation = f.choice(
            "relation",
            "accomplice reciprocal independent disputed",
            "공범·대향범·별개 범죄 또는 관계 미확정인가?",
            "146",
        )
        if relation in ("accomplice", "reciprocal"):
            f.refs.append(TOGETHER)
            separation = f.choice(
                "separation", "none temporary lasting", "해당 신문 당시 절차가 분리되었는가?", "300"
            )
            if separation != "unknown":
                f.check(
                    "separated",
                    "다른 피고인 사건에서 절차가 분리되었는가?",
                    separation != "none",
                    TOGETHER,
                )
                if separation != "none":
                    f.flag("released", "그 절차에서 피고인의 지위를 벗어났는가?", TOGETHER)
            f.notes.append("실제 분리 뒤 재병합 예정이라는 이유만으로 증인적격을 배제하지 않는다.")
        elif relation == "disputed":
            f.hold = "relationship_review"
        elif relation == "independent":
            f.refs.append("2005도7601")
            f.notes.append("절도범과 장물범의 증인 지위와 조서 작성 당시 적용 법령을 구분한다.")
            f.flag("distinct", "다른 피고인의 공소사실과 실질적으로 별개인가?", "146")
        f.flag("oath", "선서 또는 법정 예외를 확인했는가?", "156")
        if f.flag("incrimination", "자기부죄 등 증언거부권이 문제되는가?", "148", False):
            f.flag("warned", "증언거부권을 미리 설명했는가?", "160")
    elif issue == "record":
        f.refs.extend(["310", "312"])
        f.hold = "record_review"
        f.notes.append(
            "피고인신문·증언·수사기관 조서를 구분하고 공범 관계, 내용 인정 주체와 자백 보강 문제를 따로 본다."
        )
    elif issue == "defense":
        f.refs.extend(["33", "procedure-rule-15"])
        f.flag(
            "conflict_free",
            "이해관계가 대립하는 공동피고인에게 같은 국선변호인을 선정하지 않았는가?",
            "2014도13797",
        )
    elif issue == "appeal":
        level = f.choice("level", "appeal final", "항소심인가 상고심인가?", "364-2")
        ref = "392" if level == "final" else "364-2"
        f.flag("also_appealed", "해당 공동피고인도 상소했는가?", ref)
        f.flag("shared", "피고인을 위한 파기사유가 공통되는가?", ref)
    elif issue == "joinder":
        f.flag("joint_trial", "병합 등 실제로 함께 심판받는 절차인가?", "300")


def _prosecutor(f):
    f.refs.extend(["246", "prosecution-4", "prosecution-5"])
    issue = f.choice(
        "issue",
        "function minister objection legacy",
        "검사 직무·장관 지휘·이의제기 또는 종전 법령 문제인가?",
        "prosecution-4",
    )
    if issue == "minister":
        scope = f.choice(
            "scope", "general individual", "일반적 지휘인가, 구체적 사건인가?", "prosecution-9"
        )
        if scope == "individual":
            f.flag("chief_only", "검찰총장만 지휘·감독했는가?", "prosecution-9")
    elif issue == "objection":
        f.refs.append("prosecution-7")
        f.flag(
            "grounds",
            "구체적 사건의 지휘·감독에 대해 적법성 또는 정당성에 이견이 있는가?",
            "prosecution-8",
        )
        f.flag("protected", "이의제기로 인한 불이익이 없었는가?", "prosecution-8")
    elif issue == "function":
        f.flag(
            "within_duty", "공소제기·유지 등 법정 직무와 개별 근거를 확인했는가?", "prosecution-4"
        )
        f.flag("neutral", "공익의 대표자로서 공정성과 중립성을 지켰는가?", "prosecution-5")
    elif issue == "legacy":
        f.hold = "historical_law_review"
        f.notes.append(
            "종전 검찰청법의 수사개시·직무승계 등은 출제일 당시 법령과 경과규정을 별도로 검토한다."
        )


STAGES = {
    "jurisdiction": _jurisdiction,
    "joinder": _joinder,
    "allocation": _allocation,
    "disqualification": _disqualification,
    "recusal": _recusal,
    "avoidance": _avoidance,
    "accused": _accused,
    "representation": _representation,
    "counsel": _counsel,
    "codefendant": _codefendant,
    "prosecutor": _prosecutor,
}


def review(raw, as_of, trial, prosecution, links):
    if (
        not isinstance(raw, dict)
        or not raw
        or any(k not in STAGES or not isinstance(v, dict) for k, v in raw.items())
    ):
        raise ValueError("provide named court stage objects")
    if not as_of or not EFFECTIVE <= as_of <= CHECKED:
        return {
            k: Court(as_of, k, "date_review", (), (), ("기준일 검토 필요",), (), {}, {})
            for k in raw
        }
    results = {}
    for name, fn in STAGES.items():
        if name not in raw:
            continue
        f = _Facts(name, raw[name], as_of)

        def share(key, value, source):
            if value in (None, "unknown"):
                return
            given = f.data.get(key)
            if given not in (None, "unknown") and (given != value or type(given) != type(value)):
                raise ValueError("conflicting " + source + " and " + name + "." + key)
            f.data[key] = value
            links.append(source + " -> " + name + "." + key)

        if (
            name == "allocation"
            and f.data.get("action") == "amendment"
            and "amendment" in prosecution
        ):
            if prosecution["amendment"].get("mode") == "unchanged":
                raise ValueError("transfer requires an amendment")
            links.append("amendment -> allocation")
        if name == "recusal" and "disqualification" in results:
            facts = results["disqualification"].findings
            share("role", facts["role"], "disqualification.role")
            if f.data.get("cause") == "exclusion":
                share("excluded", facts["excluded"], "disqualification.excluded")
        if name == "codefendant":
            if f.data.get("issue") == "witness" and "witness" in trial:
                w = trial["witness"]
                share("oath", w.get("oath"), "witness.oath")
                if w.get("privilege") in ("incrimination", "none"):
                    share("incrimination", w["privilege"] == "incrimination", "witness.privilege")
                if w.get("privilege") == "incrimination":
                    share("warned", w.get("warned"), "witness.warned")
            if f.data.get("issue") == "defense" and "defense" in trial:
                d = trial["defense"]
                if d.get("appointment") in ("private", "none"):
                    raise ValueError("expected appointed defense counsel")
                share("conflict_free", d.get("conflict_free"), "defense.conflict_free")
        if name == "counsel" and "defense" in trial:
            if trial["defense"].get("appointment") not in (None, "unknown", "private"):
                raise ValueError("expected private counsel")
            links.append("defense -> counsel")
        fn(f)
        if name == "counsel" and trial.get("defense", {}).get("authority") is True and f.risks:
            raise ValueError("conflicting counsel authority")
        results[name] = f.finish(Court)
    return results
