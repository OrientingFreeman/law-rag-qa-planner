"""Exceptional remedies and abbreviated proceedings, scoped to one case and one phase."""

from dataclasses import replace

from . import appeal
from .custody import _article
from .evidence_review import EFFECTIVE, immediate_article
from .prosecution import CHECKED, Procedure, _Facts


class Special(Procedure):
    knowledge_id = "kr.criminal.special"
    title = "재심·비상상고·약식절차·즉결심판 검토"
    statutes = {
        **{str(n): _article(str(n)) for n in range(420, 459)},
        **{k: _article(k) for k in "66 67 309 310 312 313 326 344 457-2".split()},
        **{
            "immediate-" + n: immediate_article(n)
            for n in "2 3 4 5 7 8 8-2 9 10 11 14 15 16 19".split()
        },
        "rule-170": ("형사소송규칙 제170조", "https://www.law.go.kr/법령/형사소송규칙/제170조"),
        "cc-47": ("헌법재판소법 제47조", "https://www.law.go.kr/법령/헌법재판소법/제47조"),
    }
    precedents = {
        "2005모472": "신규성과 기존 증거를 종합한 명백성 판단",
        "2014모739": "개시결정 확정 전 재심청구인 사망",
        "2018도20698": "재심 심판 범위와 별개 사건의 추가·병합 제한",
        "2011도1932": "특별사면 후 재심의 실체 심판",
        "2018오2": "법령 적용의 전제사실 오인과 비상상고의 구별",
        "2017도10368": "즉결심판 후 적법한 정식재판청구와 공소제기",
        "2005모552": appeal.Appeal.precedents["2005모552"],
    }


IMMEDIATE_FINE_LIMIT = 200_000

GROUNDS = (
    "forgery",
    "false_testimony",
    "false_accusation",
    "changed_ruling",
    "new_evidence",
    "invalid_ip",
    "official_crime",
)


def _new_evidence(f, actor):
    relief = f.choice(
        "relief",
        "acquittal menso exemption lesser_offense reduction",
        "무죄·면소·형 면제·더 가벼운 죄 중 어떤 결과를 뒷받침하는가?",
        "420",
    )
    if relief == "reduction":
        f.check("qualifying_relief", "단순 감형을 넘어 법정 결과에 해당하는가?", False, "420")
    novelty = f.choice(
        "novelty",
        "undiscovered unavailable available considered",
        "원심 절차에서 발견 또는 제출할 수 없었던 자료인가?",
        "2005모472",
    )
    if novelty in ("available", "considered"):
        f.check("new", "종전 판단이나 제출 가능했던 자료와 구별되는가?", False, "2005모472")
    if actor == "convicted":
        f.flag(
            "no_negligence", "종전 절차에서 증거를 내지 못한 데 피고인 과실이 없는가?", "2005모472"
        )
    f.flag("combined", "기존 증거 중 새 증거의 영향을 받는 증거를 함께 평가했는가?", "2005모472")
    f.flag("reasonable_doubt", "종합하면 원판결의 사실인정에 합리적 의심이 생기는가?", "2005모472")


def _ground(f, ground, actor):
    if ground in GROUNDS:
        f.findings["number"] = GROUNDS.index(ground) + 1
    if ground == "new_evidence":
        _new_evidence(f, actor)
    elif ground == "unconstitutional":
        f.flag("penal_basis", "위헌 결정된 형벌조항이 유죄의 근거인가?", "cc-47")
        f.flag("retroactive", "종전 합헌결정 등 소급효 범위를 확인했는가?", "cc-47")
        f.notes.append("제420조 각 호와 구별하여 위헌결정의 주문·효력 범위를 확인한다.")
    elif ground == "invalid_ip":
        f.flag("listed_ip", "제6호에 열거된 권리의 침해죄인가?", "420")
        f.flag("invalid_final", "그 권리의 무효심결 또는 무효판결이 확정되었는가?", "420")
    elif ground == "changed_ruling":
        f.flag("basis", "원판결의 증거가 된 재판인가?", "420")
        f.flag("changed_final", "그 재판이 확정재판으로 변경되었는가?", "420")
    elif ground in ("forgery", "false_testimony", "false_accusation", "official_crime"):
        if ground == "official_crime":
            f.flag("official_link", "해당 재판·기소·수사 관여자의 직무범죄인가?", "420")
            if f.flag("charged_before", "원판결 선고 전에 직무범죄로 기소되었는가?", "420", False):
                f.flag("court_unaware", "원판결 법원이 이를 알지 못했는가?", "420")
            if actor != "prosecutor" and f.flag(
                "induced", "유죄 선고를 받은 사람이 범하게 한 죄인가?", "425", False
            ):
                f.check("prosecutor_only", "검사 전속 청구 제한을 지켰는가?", False, "425")
        elif ground == "false_accusation":
            f.flag("causal", "무고로 인해 유죄가 선고되었는가?", "420")
        else:
            f.flag("basis", "위변조 서류·증거물 또는 허위 증언 등이 원판결의 증거였는가?", "420")
        proof = f.choice(
            "proof",
            "criminal unavailable insufficient civil",
            "범죄 증명이 확정 형사판결에 의한 것인가? 대체 증명이 필요한가?",
            "422",
        )
        if proof == "unavailable":
            f.flag(
                "substitute",
                "증거 부족 외의 사유로 확정판결을 얻을 수 없고 범죄사실이 따로 증명되는가?",
                "422",
            )
        elif proof in ("civil", "insufficient"):
            f.check(
                "proof_basis",
                "확정 형사판결 또는 제422조 대체 증명의 요건을 갖추었는가?",
                False,
                "422",
            )


def _retrial(f):
    target = f.choice(
        "target",
        "conviction summary immediate appeal_rejected cassation_rejected acquittal procedural",
        "구제를 구하는 재판의 종류가 무엇인가?",
        "420",
    )
    f.flag("final", "대상 재판이 확정되었는가?", "420")
    f.flag("benefit", "유죄 선고를 받은 사람의 이익을 위한 청구인가?", "420")
    f.flag("original_court", "원판결 법원에 청구하는가?", "423")
    actor = f.choice(
        "actor",
        "prosecutor convicted representative family other",
        "검사·본인·법정대리인·배우자·직계친족·형제자매 중 누구인가?",
        "424",
    )
    if actor == "family":
        f.flag("death_or_disability", "본인이 사망했거나 심신장애가 있는가?", "424")
    if actor == "other":
        f.check("standing", "법정 청구권자인가?", False, "424")
    if target in ("acquittal", "procedural"):
        f.check("eligible", "유죄 확정판결 등 법정 대상인가?", False, "420")
    if target in ("summary", "immediate"):
        f.flag(
            "conviction_effect",
            "유죄로 확정판결과 같은 효력이 남아 있는가?",
            "457" if target == "summary" else "immediate-16",
        )
    ground = f.choice(
        "ground",
        " ".join(GROUNDS) + " unconstitutional",
        "제420조의 어느 사유 또는 위헌결정 특례를 검토하는가?",
        "420",
    )
    if target in ("appeal_rejected", "cassation_rejected"):
        f.flag("no_lower_retrial", "하급심 확정판결에 관한 재심판결이 아직 없는가?", "421")
        if ground != "unknown":
            f.check(
                "limited_ground",
                "기각판결에 허용되는 제1·2·7호인가?",
                ground in ("forgery", "false_testimony", "official_crime"),
                "421",
            )
    _ground(f, ground, actor)
    repeat = f.choice(
        "repeat",
        "none withdrew_self withdrew_other merits_denied form_denied",
        "동일 이유의 청구 취하자와 기각 사유를 확인했는가?",
        "429",
    )
    if repeat in ("withdrew_self", "merits_denied"):
        f.check(
            "repeat_allowed",
            "동일 이유로 다시 청구할 수 있는가?",
            False,
            "429" if repeat == "withdrew_self" else "434",
        )
    if repeat == "form_denied":
        f.flag("defect_cured", "방식 위반 등 종전 기각 원인을 해소했는가?", "433")
    f.refs.extend(["426", "427", "428", "430"])
    f.findings["automatic_stay"] = False
    f.notes.append(
        "집행 종료만으로 청구가 제한되지는 않는다. 청구 후 검사의 집행정지와 개시 시 법원의 정지결정을 나눈다."
    )


def _opening(f):
    if f.flag(
        "claimant_died", "청구에 대한 결정 확정 전에 청구인이 사망했는가?", "2014모739", False
    ):
        f.hold = "termination_review"
        f.findings["decision"] = "termination"
        return
    f.flag("heard", "청구인·상대방 및 필요한 경우 유죄 선고를 받은 본인의 의견을 들었는가?", "432")
    f.refs.append("431")
    f.notes.append("개시 전 사실조사의 필요성과 본안의 증거조사를 구별한다.")
    outcome = f.choice(
        "decision",
        "form_denial merits_denial grant competing_appeal competing_cassation pending",
        "형식 기각·이유 없음·개시·경합 중 어떤 결정인가?",
        "435",
    )
    basis = {
        "form_denial": "433",
        "merits_denial": "434",
        "grant": "435",
        "competing_appeal": "436",
        "competing_cassation": "436",
    }
    if outcome in basis:
        f.refs.extend([basis[outcome], "437"])
        f.findings["immediate_under_437"] = outcome != "competing_cassation"
    if outcome == "grant":
        f.findings["opening_final"] = f.flag(
            "opening_final", "개시결정이 확정되었는가?", "438", False
        )
        f.findings["stay"] = "court_order_only"
    if outcome == "pending" or (outcome == "grant" and f.findings["opening_final"] is False):
        f.hold = "opening_pending"


def _rehearing(f):
    f.flag("opening_final", "개시결정 확정과 경합 여부를 확인했는가?", "438")
    status = f.choice(
        "status",
        "ordinary deceased irreversible",
        "사망 또는 회복 불가능한 심신장애 특례인가?",
        "438",
    )
    if status in ("deceased", "irreversible"):
        f.flag("counsel_present", "변호인이 출석했는가? 미선임 시 직권 선임을 확인한다.", "438")
        f.notes.append("제438조 제2항의 공판정지·공소기각 예외와 본인 불출석 심판을 확인한다.")
    f.flag("same_case", "별도 공소사실 추가나 별건 병합 없이 재심대상을 지켰는가?", "2018도20698")
    if f.flag(
        "partial_joint", "하나의 형을 선고한 경합범 일부에만 재심사유가 있는가?", "438", False
    ):
        f.hold = "joint_scope_review"
        f.notes.append("개시결정의 형식적 범위와 재심사유 없는 부분의 실질심리 및 양형을 구별한다.")
    if f.flag(
        "special_pardon",
        "원판결 확정 뒤 형 선고의 효력을 잃게 하는 특별사면이 있었는가?",
        "2011도1932",
        False,
    ):
        f.refs.append("326")
        f.notes.append("특별사면을 일반사면에 의한 면소와 구별하고 실체 심판을 검토한다.")
    result = f.choice(
        "result", "pending conviction acquittal other", "재심 본안 결과는 무엇인가?", "438"
    )
    if result == "conviction":
        appeal._compare_penalties(f, "439")
    elif result == "acquittal":
        if (
            f.flag(
                "publication_declined",
                "제440조의 의사표시권자가 공시를 원하지 않는다고 표시했는가?",
                "440",
                False,
            )
            is False
        ):
            f.flag("published", "관보와 법원 소재지 신문에 공고했는가?", "440")
    if result != "pending" and result != "unknown":
        f.findings["replacement_final"] = f.flag(
            "replacement_final", "재심판결 자체가 확정되었는가?", "2018도20698", False
        )
    f.notes.append("개시결정 확정만으로 종전 유죄판결의 효력을 소멸시키지 않는다.")


def _extraordinary(f):
    f.flag("final", "대상 판결이 확정되었는가?", "441")
    actor = f.choice(
        "actor", "prosecutor_general prosecutor accused other", "신청권자가 검찰총장인가?", "441"
    )
    if actor != "unknown":
        f.check("authority", "검찰총장이 신청했는가?", actor == "prosecutor_general", "441")
    f.flag("written_supreme", "이유를 기재한 신청서를 대법원에 제출했는가?", "442")
    f.flag("within_request", "신청서에 포함된 이유의 범위 안인가?", "444")
    scope = f.choice(
        "inquiry",
        "none jurisdiction acceptance procedure merits",
        "사실조사가 관할·공소 수리·소송절차에 한정되는가?",
        "444",
    )
    if scope == "merits":
        f.check("scope", "실체 사실의 재조사를 피했는가?", False, "444")
    ground = f.choice(
        "ground",
        "judgment procedure fact_only unfounded",
        "원판결 법령위반과 절차 위반, 전제사실 오인을 구별했는가?",
        "441",
    )
    f.refs.extend(["443", "445", "446", "447", "2018오2"])
    if ground == "fact_only":
        f.check("law_error", "단순한 전제사실 오인을 넘어 심판의 법령 위반인가?", False, "2018오2")
    elif ground == "judgment":
        adverse = f.flag("adverse", "원판결이 피고인에게 불이익한가?", "446", False)
        if adverse is not None:
            f.findings.update(
                candidate="retry_case" if adverse else "quash_part", affects_accused=adverse
            )
    elif ground in ("procedure", "unfounded"):
        f.findings.update(
            candidate="quash_procedure" if ground == "procedure" else "dismiss",
            affects_accused=False,
        )
    if f.risks:
        f.findings.pop("candidate", None)
        f.findings.pop("affects_accused", None)
        f.hold = "extraordinary_review"


def _summary(f):
    f.flag("prosecutor", "검사가 관할 지방법원에 청구했는가?", "448")
    f.flag("indictment", "기소와 동시에 서면으로 청구했는가?", "449")
    f.flag("materials", "필요한 증거서류와 증거물을 함께 제출했는가?", "rule-170")
    penalty = f.choice(
        "penalty",
        "fine minor_fine confiscation detention prison other",
        "벌금·과료·몰수 범위의 처분인가?",
        "448",
    )
    suitable = f.flag("suitable", "약식명령에 적합한 사건인가?", "450", False)
    if penalty in ("detention", "prison", "other") or suitable is False:
        f.hold = "ordinary_trial_review"
        f.notes.append("약식명령이 불가능하거나 부적절하면 공판절차로 심판한다.")
        return
    f.flag("contents", "범죄사실·적용법령·형·부수처분·7일 내 정식재판 안내가 있는가?", "451")
    f.flag("served", "검사와 피고인에게 재판서를 송달했는가?", "452")
    f.refs.extend(["309", "310"])
    f.notes.append("약식명령에는 즉결심판의 자백보강 특례를 적용하지 않는다.")


def _immediate(f):
    f.flag("chief", "관할 경찰서장 또는 해양경찰서장이 관할법원에 청구했는가?", "immediate-3")
    f.flag("materials", "서류·증거물을 청구와 동시에 제출했는가?", "immediate-4")
    penalty = f.choice(
        "penalty", "fine minor_fine detention other", "예상하는 처분의 종류는?", "immediate-2"
    )
    over = False
    if penalty == "fine":
        amount = f.data.pop("amount", None)
        if amount is not None and (type(amount) is not int or amount <= 0):
            raise ValueError("fine in won")
        over = amount is not None and amount > IMMEDIATE_FINE_LIMIT
        f.findings["amount"] = amount
        f.check(
            "limit",
            "벌금 20만원 이하인가?",
            None if amount is None else not over,
            "immediate-2",
            False,
        )
    suitable = f.flag("suitable", "즉결심판에 적합한 사건인가?", "immediate-5", False)
    if over or penalty == "other" or suitable is False:
        f.hold = "rejection_referral_review"
        f.flag(
            "referred",
            "청구기각 결정 후 경찰서장이 지체 없이 관할 공소청 등으로 송치했는가?",
            "immediate-5",
        )
        return
    mode = f.choice(
        "mode",
        "present absent papers",
        "출석·불출석·개정 없는 서면심판 중 어느 경우인가?",
        "immediate-8",
    )
    if mode == "present":
        f.flag("notice", "사건 내용과 진술거부권을 알리고 변명할 기회를 주었는가?", "immediate-9")
    if mode == "absent":
        f.refs.append("immediate-8-2")
        if penalty not in ("fine", "minor_fine"):
            f.flag(
                "permitted", "불출석심판 청구 및 법원 허가 등 별도 근거가 있는가?", "immediate-8-2"
            )
    if mode == "papers":
        f.flag("paper_basis", "상당한 이유와 피고인 진술서 및 제출 자료가 있는가?", "immediate-7")
    f.flag("pronouncement", "선고 또는 송달 방식과 정식재판 안내를 확인했는가?", "immediate-11")
    f.refs.extend(["immediate-10", "309"])
    f.findings["exceptions"] = ["310", "312(3)", "313"]
    f.notes.append("제310조·제312조 제3항·제313조 특례와 자백의 임의성 심사를 구별한다.")


def _formal(f):
    source = f.choice(
        "source",
        "summary immediate",
        "약식명령 또는 즉결심판 중 어느 재판인가?",
        "immediate-14" if f.data.get("source") == "immediate" else "453",
    )
    if source == "unknown":
        return
    summary = source == "summary"
    ref = "453" if summary else "immediate-14"
    actor = f.choice(
        "actor",
        "accused prosecutor" if summary else "accused chief",
        "청구권자와 청구 방향은?",
        ref,
    )
    state = f.choice(
        "state",
        "filed accepted withdrawn rejected judgment expired waived",
        "청구·적법한 공판 전환·취하·기각·판결·기간 경과·포기 중 현재 단계는?",
        ref,
    )
    f.findings["original_effect"] = "unresolved"
    if state == "unknown" or actor == "unknown":
        return
    if state in ("filed", "accepted", "judgment"):
        if summary:
            if (
                actor == "prosecutor"
                and isinstance(f.data.get("period"), dict)
                and "warden" in f.data["period"]
            ):
                raise ValueError("prison receipt requires an accused")
            appeal._filing(f, "formal")
            f.flag("notified", "검사와 피고인에게 청구 사실을 통지했는가?", "453")
        else:
            if actor == "chief":
                f.flag("favorable", "제11조 제5항 무죄·면소·공소기각 재판인가?", "immediate-11")
                f.flag("approved", "검사의 승인을 받았는가?", ref)
                f.flag("to_judge", "판사에게 서면 제출했는가?", ref)
            else:
                f.flag("to_chief", "경찰서장에게 정식재판청구서를 제출했는가?", ref)
                f.flag("forwarded", "경찰서장이 지체 없이 판사에게 송부했는가?", ref)
            appeal._extension(f)
            appeal._clock(
                f, "period", "선고·고지부터 7일 내 청구인가?", ref, inmate=actor == "accused"
            )
            period = f.periods.get("period", {})
            if "court_receipt" in period:
                period["chief_receipt"] = period.pop("court_receipt")
            if "transfer" in f.data:
                appeal._clock(
                    f, "transfer", "판사의 청구서 접수일부터 7일 내 기록을 송부했는가?", ref
                )
                received = period.get("chief_receipt") or period.get("end")
                if received and f.periods.get("transfer", {}).get("start", received) < received:
                    raise ValueError("record transfer before request")
            f.refs.append("2017도10368")
            f.notes.append("적법한 청구라면 경찰서장의 즉결심판청구가 공소제기와 같은 기능을 한다.")
        f.refs.append("455")
        if state in ("filed", "accepted"):
            f.findings["original_effect"] = "pending"
            if state == "filed" and not f.hold and not f.risks:
                f.hold = "acceptance_review"
            f.notes.append("청구만으로 원재판이 실효되지는 않는다. 양쪽 청구와 적법성을 확인한다.")
            return
        f.refs.append("456" if summary else "immediate-15")
        f.findings["original_effect"] = "lapsed"
        f.notes.append("정식재판 판결에 따른 실효와 그 판결 자체의 확정은 구별한다.")
        return
    if state == "waived" and summary:
        if actor == "accused":
            f.check("waiver", "피고인의 정식재판청구 포기 금지를 지켰는가?", False, "453")
        else:
            f.hold = "effect_review"
        return
    completed = True
    if state == "withdrawn":
        completed = f.flag("before_judgment", "제1심 선고 전에 적법하게 취하했는가?", "454")
    if state == "rejected":
        completed = f.flag(
            "rejection_final", "청구기각결정이 확정되었는가? 즉시항고 여부를 확인한다.", "455"
        )
        if not summary:
            f.hold = "effect_review"
            f.notes.append(
                "즉결심판법 제16조에 열거된 사유와 구별하여 기각 후 효력을 별도 검토한다."
            )
            return
    final_ref = "457" if summary else "immediate-16"
    if (
        f.flag(
            "all_resolved",
            "양측의 기간 경과·포기·취하 등 사유와 다른 유효한 청구가 없음을 확인했는가?",
            final_ref,
        )
        and completed is True
        and not f.risks
    ):
        f.findings["original_effect"] = "final_candidate"


STAGES = {
    "retrial": _retrial,
    "opening": _opening,
    "rehearing": _rehearing,
    "extraordinary": _extraordinary,
    "summary": _summary,
    "immediate": _immediate,
    "formal": _formal,
}


def _share(data, key, value, links, source):
    if value is None or value == "unknown":
        return
    if (
        key in data
        and data[key] is not None
        and data[key] != "unknown"
        and (data[key] != value or type(data[key]) is not type(value))
    ):
        raise ValueError("conflicting " + source)
    data[key] = value
    links.append(source)


def review(raw, as_of, judgment, appeal_data, screens, stmt, links):
    if (
        not isinstance(raw, dict)
        or not raw
        or raw.keys() - STAGES.keys()
        or not all(isinstance(v, dict) for v in raw.values())
    ):
        raise ValueError("provide named special procedure objects")
    if not any(
        raw.keys() <= allowed
        for allowed in (
            {"retrial", "opening", "rehearing"},
            {"extraordinary"},
            {"summary", "formal"},
            {"immediate", "formal"},
        )
    ):
        raise ValueError("separate special proceedings")
    results = {}
    prior = judgment.get("prior", {})
    for key, fn in STAGES.items():
        if key not in raw:
            continue
        if not as_of or not EFFECTIVE <= as_of <= CHECKED:
            results[key] = Special(
                as_of, key, "date_review", (), (), ("기준일 검토 필요",), (), {}, {}
            )
            continue
        f = _Facts(key, raw[key], as_of)
        if key in ("retrial", "extraordinary") and prior and prior.get("same_person") is True:
            _share(f.data, "final", prior.get("final"), links, "prior.final -> " + key)
            if key == "retrial" and prior.get("kind") in ("summary", "conviction", "acquittal"):
                _share(f.data, "target", prior["kind"], links, "prior.kind -> retrial.target")
        if key == "rehearing":
            if "opening" in results:
                opened = results["opening"].findings
                if (
                    opened.get("decision") not in ("grant", "unknown")
                    or opened.get("opening_final") is False
                ):
                    raise ValueError("rehearing without final opening")
                _share(
                    f.data,
                    "opening_final",
                    opened.get("opening_final"),
                    links,
                    "opening -> rehearing.opening_final",
                )
            if "defense" in screens and f.data.get("status") in ("deceased", "irreversible"):
                _share(
                    f.data,
                    "counsel_present",
                    screens["defense"].findings.get("counsel_present"),
                    links,
                    "defense -> rehearing.counsel_present",
                )
        if key == "formal":
            for source in ("summary", "immediate"):
                if source in results:
                    if results[source].route in (
                        "ordinary_trial_review",
                        "rejection_referral_review",
                    ):
                        raise ValueError("no order for formal request")
                    _share(f.data, "source", source, links, source + " -> formal.source")
        fn(f)
        results[key] = f.finish(Special)
    if any(r.route == "date_review" for r in results.values()):
        return results, stmt
    formal = results.get("formal")
    if appeal_data:
        kind = appeal_data.get("kind")
        if kind == "formal" and formal and formal.findings["source"] == "summary":
            if "filing" in appeal_data or formal.findings.get("state") not in (
                "accepted",
                "judgment",
            ):
                raise ValueError("provide a single summary filing")
            if "sentence" in appeal_data:
                expected = {"accused": "defense", "prosecutor": "prosecution"}.get(
                    formal.findings.get("actor")
                )
                if appeal_data["sentence"].get("position") not in (
                    None,
                    "unknown",
                    "both",
                    expected,
                ):
                    raise ValueError("conflicting summary applicant")
            links.append("formal -> appeal.formal")
        elif kind == "immediate" and ("opening" in results or formal):
            if formal and formal.findings.get("state") != "rejected":
                raise ValueError("expected rejection of formal request")
            if not formal and not results["opening"].findings.get("immediate_under_437"):
                raise ValueError("no immediate appeal under article 437")
            links.append("special decision -> appeal_challenge")
        else:
            raise ValueError("separate other appeals")
    if formal and formal.findings.get("state") == "filed" and "attendance" in screens:
        raise ValueError("confirm acceptance before combining trial attendance")
    if evidence_phase(results) in ("immediate", "summary_order") and "attendance" in screens:
        raise ValueError("separate trial attendance from abbreviated proceedings")
    if stmt:
        procedure = evidence_phase(results)
        if procedure:
            if stmt.procedure not in ("unknown", procedure):
                raise ValueError("conflicting evidence procedure")
            stmt = replace(stmt, procedure=procedure)
            links.append("special -> confession.procedure")
    return results, stmt


def evidence_phase(results):
    if "formal" in results:
        if results["formal"].findings.get("state") in ("accepted", "judgment"):
            return "trial"
        return None
    if "immediate" in results and results["immediate"].route != "rejection_referral_review":
        return "immediate"
    if "summary" in results and results["summary"].route != "ordinary_trial_review":
        return "summary_order"
    return None
