"""One remedy and one contested part. No automatic ruling on finality or relief."""

from __future__ import annotations

from .custody import _article
from .evidence_review import EFFECTIVE
from .prosecution import CHECKED, Procedure, _date, _Facts

ARTICLES = """23 66 67 184 243-2 328 338 339 340 341 342 343 344 345 346 347 348 349 350
351 352 353 354 355 356 357 358 359 361 361-2 361-3 361-4 361-5 364 368
371 374 375 377 378 379 380 383 384 390 396 397 399 402 403 404 405 406
409 410 415 416 417 418 419 453 457-2 458""".split()


class Appeal(Procedure):
    knowledge_id = "kr.criminal.appeal"
    title = "상소·항고와 형의 변경 검토"
    statutes = {k: _article(k) for k in ARTICLES}
    statutes.update(
        {
            "courts-8": ("법원조직법 제8조", "https://www.law.go.kr/법령/법원조직법/제8조"),
            "rule-156-2": (
                "형사소송규칙 제156조의2",
                "https://www.law.go.kr/법령/형사소송규칙/제156조의2",
            ),
        }
    )
    precedents = {
        "2005모552": "약식명령 정식재판청구서 제출에 재소자 특칙 준용",
        "92모21": "검사의 주문 불복과 이유만의 불복",
        "2015도7821": "변호인의 상소취하와 피고인의 명시적 구술동의",
        "2005모507": "공시송달 경위와 상소권회복",
        "2004도5014": "포괄일죄 일부 상소와 심판 범위",
        "2001도1314": "파기이유의 기속력과 증거관계 변동",
        "98도2111": "검사의 해당 부분 항소이유 미제출과 불이익변경금지",
        "2004도6784": "주문 전체의 실질적 비교 기준 (구법상 정식재판 부분 제외)",
    }


def _clock(f, key, label, ref, days=7, *, inmate=False, record_only=False):
    # 'end' is the actual receipt by the court. A prison receipt is a distinct event.
    raw = f.data.pop(key, None)
    if raw is not None and not isinstance(raw, dict):
        raise ValueError(key)
    receipt = None
    prison = False
    if inmate and raw and "warden" in raw:
        raw = raw.copy()
        prison = True
        receipt = raw.get("end")
        raw["end"] = raw.pop("warden")
        if not isinstance(raw["end"], str):
            raise ValueError("warden")
        if receipt is not None and not (_date(raw["end"]) <= _date(receipt) <= f.when):
            raise ValueError("court receipt before prison receipt or after review")
        f.refs.append("344")
        f.notes.append("재소 피고인이 소장 또는 직무대리자에게 낸 날을 사용했다.")
    f.refs.append(ref)
    within = f.period(key, label, ref, days=days, derived=raw, record_only=record_only)
    if raw is not None:
        info = f.periods[key]
        info["days"] = days
        if prison:
            info["submitted_to"] = "warden"
            info["court_receipt"] = receipt
    return within


def _extension(f):
    if f.flag(
        "extension", "거리 등 법정기간 연장 또는 별도 특례의 적용 가능성이 있는가?", "67", False
    ):
        f.hold = "extension_review"
        f.notes.append("계산값은 연장 전의 기본기간이다. 특례와 실제 만료일을 별도 확인한다.")


def _standing(f, kind):
    actor = f.choice(
        "actor",
        "accused prosecutor representative relative counsel recipient other",
        "상소 주체와 원심 대리·변호 관계를 확인했는가?",
        "338",
    )
    if actor == "recipient":
        f.check("order", "당사자 외의 자가 자신이 받은 결정에 항고하는가?", kind in ORDERS, "339")
    if actor == "other":
        f.check("authority", "별도의 법정 권한이 있는가?", False, "338")
    if actor in ("representative", "relative", "counsel"):
        f.flag(
            "for_accused",
            "피고인의 이익을 위한 상소인가?",
            "340" if actor == "representative" else "341",
        )
        if actor != "representative":
            f.flag("no_opposition", "피고인이 명시한 의사에 반하지 않는가?", "341")
    f.flag("interest", "주문 변경으로 얻을 구체적인 이익이 있는가?", "338")
    f.flag(
        "operative",
        "판단 이유만이 아니라 주문에 대한 불복인가?",
        "92모21" if actor == "prosecutor" else "338",
    )
    f.flag("no_bar", "취하·동의 등 재상소 제한이 없는가?", "354")


def _filing(f, kind):
    time, form = {"appeal": ("358", "359"), "cassation": ("374", "375"), "formal": ("453", "453")}[
        kind
    ]
    formal = kind == "formal"
    f.findings["trigger"] = "summary_notice" if formal else "pronouncement_or_notice"
    f.flag(
        "trigger_verified",
        (
            "약식명령 고지일인가?"
            if formal
            else "판결 선고·고지일을 확인했는가? 등본 송달일과 구별한다."
        ),
        "453" if formal else "343",
    )
    f.flag("written_original", "서면을 원심 또는 약식명령 법원에 제출했는가?", form)
    _extension(f)
    _clock(f, "period", "제기기간 7일을 지켰는가?", time, inmate=True)
    if formal and f.periods.get("period", {}).get("submitted_to") == "warden":
        f.refs.extend(["458", "2005모552"])


def _brief(f, kind, screens, links):
    second = kind == "appeal"
    send, notify, ref, reject = (
        ("361", "361-2", "361-3", "361-4") if second else ("377", "378", "379", "380")
    )
    if "forwarding" in f.data:
        _clock(f, "forwarding", "원심의 상소장 접수부터 기록 송부까지 14일 이내인가?", send, 14)
    f.flag("notified", "기록접수통지의 적법성과 변호인별 통지일을 확인했는가?", notify)
    if "defense" in screens:
        links.append("defense.mandatory -> appeal_brief")
        if screens["defense"].findings.get("mandatory") is not False:
            f.flag(
                "counsel_notice",
                "상소심 변호인 선정 및 별도 통지·재통지 여부를 확인했는가?",
                "rule-156-2",
            )
            if not second:
                f.refs.append("399")
    _extension(f)
    f.findings["trigger"] = "record_notice"
    timely = _clock(
        f,
        "reasons",
        "기록접수통지 후 20일 내 이유서를 제출했는가?",
        ref,
        20,
        inmate=True,
        record_only=True,
    )
    submitted = f.periods.get("reasons", {}).get("end")
    if submitted:
        f.flag("appellate_court", "이유서를 해당 상소법원에 제출했는가?", ref)
    if timely is not True:
        exceptions = [f.read("in_petition")]
        if second:
            exceptions.append(f.read("official_inquiry"))
        exception = True if any(exceptions) else None if None in exceptions else False
        if not submitted:
            absent = f.read("not_filed")
            period = f.periods.get("reasons", {})
            if (
                absent
                and period.get("holidays_checked")
                and period["weekend_adjusted"] < f.when.isoformat()
            ):
                timely = False
                f.findings["non_submission_after_basic_period"] = True
        f.findings["dismissal_exception"] = exception
        if exception is True:
            f.notes.append(
                "상소장에 적힌 이유 등 기각 예외를 확인한다. 늦게 추가한 이유는 별도로 검토한다."
            )
        f.check(
            "reasons",
            "이유서 제출 또는 상소장 이유 기재 등 기각 예외가 확인되는가?",
            True if exception else False if timely is False and exception is False else None,
            reject,
        )
    else:
        f.check("reasons", "통지 후 20일 내 제출했는가?", True, ref)
    if "answer" in f.data:
        f.findings["answer_required"] = second
        _clock(
            f,
            "answer",
            "이유서 부본 등 송달 후 10일 이내 답변인가?",
            ref,
            10,
            record_only=not second,
        )
        if not second:
            f.notes.append("상고심 답변서 제출은 임의적이다.")


def _recovery(f, kind):
    if kind == "formal":
        f.refs.append("458")
    f.flag("without_fault", "본인 또는 대리인이 책임질 수 없는 사유로 기간을 놓쳤는가?", "345")
    if f.flag("public_notice", "공시송달이 있었는가?", "2005모507", False):
        f.flag(
            "service_reviewed",
            "소재 확인 조치, 주소 변경 및 판결을 알게 된 경위를 확인했는가?",
            "2005모507",
        )
    f.flag("substantiated", "책임질 수 없는 사유와 소멸일을 소명했는가?", "346")
    f.flag("written_original", "원심법원에 회복청구서를 제출했는가?", "346")
    f.flag("simultaneous", "청구와 동시에 상소를 제기했는가?", "346")
    _extension(f)
    _clock(f, "period", "사유가 해소된 날부터 7일 이내인가?", "346", inmate=kind != "formal")
    f.refs.extend(["347", "348"])
    if kind != "formal":
        f.refs.append("355")
    f.findings.update(trigger="cause_removed", stay="by_order", objection="immediate")
    f.notes.append("회복 허부 결정과 별도의 집행정지 결정 유무를 확인한다.")


def _withdrawal(f, kind):
    action = f.choice("action", "waive withdraw", "상소 전 포기인가, 제기 후 취하인가?", "349")
    actor = f.choice(
        "actor",
        "accused prosecutor representative relative counsel recipient",
        "누가 의사표시했는가?",
        "349",
    )
    if actor == "recipient":
        f.check("recipient_order", "제339조의 결정 수령자인가?", kind in ORDERS, "339")
    if actor == "accused" and f.flag("has_rep", "법정대리인이 있는가?", "350", False):
        f.flag(
            "rep_consent_or_exception", "대리인 동의 또는 동의를 얻을 수 없는 예외가 있는가?", "350"
        )
    if action == "waive":
        if actor in ("accused", "relative", "counsel"):
            f.flag(
                "not_capital_or_life", "사형·무기형 선고에 대한 포기 제한에 해당하지 않는가?", "349"
            )
        if actor in ("representative", "relative", "counsel"):
            f.hold = "authority_review"
    if action == "withdraw" and actor in ("representative", "relative", "counsel"):
        f.flag("express_consent", "피고인의 서면 또는 공판정의 명시적 동의가 확인되는가?", "351")
        f.refs.append("2015도7821")
    if (
        f.choice("form", "written oral_in_court", "서면 또는 공판정에서 한 구술인가?", "352")
        == "oral_in_court"
    ):
        f.flag("recorded", "구술 취지를 조서에 기재했는가?", "352")
    venue = f.choice("venue", "original appellate", "어느 법원에 제출했는가?", "353")
    if action == "waive" and venue == "appellate":
        f.check("venue_rule", "포기를 원심법원에 했는가?", False, "353")
    if action == "withdraw" and venue == "original":
        f.flag("before_transfer", "기록을 송부하기 전인가?", "353")
    f.refs.extend(["354", "355", "356"])
    f.notes.append(
        "취하자와 포기·취하 동의자의 재상소 제한, 재소자 특칙 및 상대방 통지를 확인한다."
    )


def _scope(f, kind):
    part = f.choice(
        "part",
        "challenged inseparable separable",
        "해당 부분은 직접 불복했거나 그와 불가분인가?",
        "342",
    )
    f.findings["transferred"] = None if part == "unknown" else part != "separable"
    if part == "separable":
        f.hold = "outside_transfer"
        return
    if part == "inseparable":
        f.refs.append("2004도5014")
        if (
            f.flag("in_dispute", "이심된 부분 중 당사자 사이 공방 대상으로 남아 있는가?", "342")
            is not True
        ):
            f.hold = "dispute_review"
    second = kind == "appeal"
    included = f.flag(
        "included",
        "해당 이유가 적법한 이유서 등 심판 대상에 포함되는가?",
        "364" if second else "384",
        False,
    )
    ground = None
    if second:
        f.refs.append("361-5")
        if included is False:
            f.flag("affects", "직권심판을 검토할 만큼 판결에 영향을 미칠 사유인가?", "364")
    else:
        ground = f.choice(
            "ground",
            "law change retrial fact sentence other",
            "상고이유가 제383조 어느 유형에 속하는가?",
            "383",
        )
        f.refs.extend(["380", "390"])
        if ground == "law":
            f.flag("affects", "판결에 영향을 미친 법령 위반인가?", "383")
        if ground in ("fact", "sentence"):
            f.flag("threshold", "실제 선고형이 사형·무기 또는 10년 이상 징역·금고인가?", "383")
            f.flag(
                "serious",
                "판결에 영향을 미친 중대한 사실오인 또는 현저한 양형부당 사유인가?",
                "383",
            )
            f.check("raised", "제4호의 사유가 상고이유서에 포함되었는가?", included, "384")
        if ground == "other":
            f.check("statutory", "법정 상고이유인가?", False, "380")
        f.notes.append(
            "항소심에서 주장하거나 직권으로 판단한 범위와 새로운 주장의 허용 여부를 확인한다."
        )
    if included is not None:
        f.findings["review_mode"] = "stated" if included else "ex_officio_check"
        if not second and not included and ground in ("fact", "sentence", "other"):
            f.findings["review_mode"] = "outside_ex_officio"


def _penalty(f, key, ref):
    raw = f.data.pop(key, None)
    if raw is None:
        f.check(key, "비교할 두 주문의 형종·형량을 확인했는가?", None, ref)
        return
    if not isinstance(raw, dict) or set(raw) != {"kind", "amount"}:
        raise ValueError(key)
    if (
        raw["kind"] not in ("fine", "prison")
        or type(raw["amount"]) is not int
        or raw["amount"] <= 0
    ):
        raise ValueError(key)
    f.findings[key] = raw.copy()
    return raw


def _sentence(f, kind):
    formal = kind == "formal"
    ref = "457-2" if formal else "368"
    if kind == "cassation":
        f.refs.extend(["396", "399"])
        f.notes.append("파기자판 여부와 환송 전후의 불복 범위를 따로 대조한다.")
    positions = (
        "defense prosecution both" if formal else "defense prosecution both prosecutor_for_accused"
    )
    if kind == "appeal":
        positions += " prosecution_rejected"
    position = f.choice("position", positions, "같은 부분에 대한 유효한 불복의 주체와 방향은?", ref)
    if position == "prosecution_rejected":
        f.refs.append("98도2111")
        verified = f.flag(
            "rejection_verified",
            "피고인 항소가 남고 검사는 그 부분의 이유 미제출로 결정 기각할 경우인가?",
            "361-4",
        )
        if verified is not True:
            f.hold = "prosecutor_scope_review"
            return
    if position == "unknown":
        return
    if position in ("prosecution", "both"):
        f.findings["rule"] = "prosecutor_scope_review"
        f.notes.append("검사의 불복 범위와 유효성, 앞선 심급의 제한을 별도로 확인한다.")
        f.hold = "prosecutor_scope_review"
        return
    f.findings["rule"] = "kind_only" if formal else "non_aggravation"
    if not formal:
        f.refs.append("2004도6784")
    _compare_penalties(f, ref, formal)


def _compare_penalties(f, ref, formal=False):
    simple = f.flag(
        "simple",
        "단일 벌금 또는 유기징역 실형으로 집행유예·부가형·병합 등 추가 비교 요소가 없는가?",
        ref,
        False,
    )
    if simple is not True:
        if simple is False:
            f.hold = "whole_order_review"
            f.notes.append(
                "집행유예, 부정기형, 몰수·추징, 환형유치, 병합·분리 등 주문 전체를 대조한다."
            )
        return
    before, after = _penalty(f, "before", ref), _penalty(f, "after", ref)
    if not before or not after:
        return
    if formal and before["kind"] != "fine":
        raise ValueError("expected summary fine")
    changed = before["kind"] != after["kind"]
    higher = after["kind"] == "prison" if changed else after["amount"] > before["amount"]
    f.findings.update(kind_changed=changed, increase_candidate=higher)
    if formal and higher and not changed:
        f.flag("reasons_given", "증액한 양형 이유를 판결서에 적었는가?", ref)
    else:
        f.check(
            "no_increase",
            "형종 상향이 없는가?" if formal else "원심보다 무거운 형을 피했는가?",
            not higher,
            ref,
        )


def _remand(f, kind):
    f.refs.extend(["397", "courts-8"])
    ground = f.flag("ground", "그 사건의 파기이유가 된 사실상·법률상 판단인가?", "courts-8", False)
    changed = f.flag(
        "changed", "새 증거로 판단의 기초인 증거관계에 변동이 생겼는가?", "2001도1314", False
    )
    charge = f.flag(
        "charge_changed", "공소사실 변경 등으로 판단 전제가 달라졌는가?", "2001도1314", False
    )
    if changed or charge or ground is False:
        f.hold = "binding_scope_review"
    elif ground and changed is False and charge is False:
        f.findings["binding_candidate"] = True


def _challenge(f, kind):
    stay = "by_order"
    if kind in ORDERS:
        f.refs.append("402")
        f.flag("original", "원심법원에 항고장을 제출했는가?", "406")
        if kind == "preservation":
            f.flag("rejected", "증거보전청구를 기각한 결정인가?", "184")
            stay = "special_review"
            f.notes.append(
                "제184조 제4항의 별도 항고기간이다. 즉시항고의 집행정지 효과를 자동 부여하지 않는다."
            )
        elif kind == "ordinary":
            f.flag(
                "permitted",
                "특별한 제한이 없고 관할·판결 전 절차결정이면 제403조 제2항 예외인가?",
                "403",
            )
            f.flag("benefit", "취소로 얻을 실익이 남아 있는가?", "404")
        else:
            if kind == "immediate":
                f.flag("express", "즉시항고를 허용한 개별 규정이 있는가?", "402")
            else:
                f.flag("higher_order", "항고법원 또는 고등법원 결정에 대한 대법원 불복인가?", "415")
                f.flag("legal_error", "재판에 영향을 미친 법령 위반인가?", "415")
            stay = "statutory"
            f.refs.append("410")
    else:
        judge = kind == "judge"
        ref = "416" if judge else "417"
        f.refs.append("419")
        f.flag(
            "authority",
            "재판장 또는 수명법관의 재판인가?" if judge else "검사 또는 사법경찰관의 처분인가?",
            ref,
        )
        subject = f.choice(
            "subject",
            "detention seizure return other "
            + ("recusal bail appraisal witness_cost" if judge else "participation"),
            "취소·변경을 구하는 재판 또는 처분은 무엇인가?",
            ref,
        )
        if subject == "other":
            f.check("enumerated", "법정 준항고 대상에 속하는가?", False, ref)
        if subject == "participation":
            f.refs.append("243-2")
        if judge:
            f.flag("affiliated", "해당 법관 소속 법원에 청구했는가?", "416")
            if subject == "witness_cost":
                stay = "statutory"
            elif subject in ("unknown", "other"):
                stay = "unresolved"
        else:
            f.flag(
                "written_venue",
                "직무집행지 관할법원 또는 검사 소속 공소청·지청 대응 법원에 서면 청구했는가?",
                "418",
            )
            f.notes.append(
                "제416조 제3항의 7일을 적용하지 않는다. 처분의 존속과 불복 실익을 확인한다."
            )
    if stay == "by_order":
        f.refs.append("409")
    f.findings["default_stay"] = stay
    if kind not in ("ordinary", "investigator"):
        _extension(f)
        f.findings["trigger"] = "notice"
        days, basis = {"judge": (7, "416"), "preservation": (3, "184")}.get(kind, (7, "405"))
        _clock(f, "period", f"고지일부터 {days}일 이내인가?", basis, days, inmate=kind in ORDERS)
    f.notes.append("집행정지는 일반 규정 기준이다. 개별법 특칙과 실제 정지 여부를 대조한다.")


ORDERS = ("ordinary", "immediate", "reappeal", "preservation")
JUDGMENTS = ("appeal", "cassation")
STAGES = {
    "standing": (_standing, JUDGMENTS + ORDERS),
    "filing": (_filing, JUDGMENTS + ("formal",)),
    "challenge": (_challenge, ORDERS + ("judge", "investigator")),
    "recovery": (_recovery, JUDGMENTS + ("immediate", "reappeal", "formal")),
    "withdrawal": (_withdrawal, JUDGMENTS + ORDERS),
    "brief": (_brief, JUDGMENTS),
    "scope": (_scope, JUDGMENTS),
    "remand": (_remand, JUDGMENTS),
    "sentence": (_sentence, JUDGMENTS + ("formal",)),
}


def _timeline(results, links):
    """The brief belongs to the same filing. No invented service or receipt dates."""
    brief = results.get("appeal_brief")
    if not brief:
        return
    periods = brief.periods
    forwarded = periods.get("forwarding", {})
    reasons = periods.get("reasons", {})
    answer = periods.get("answer", {})
    previous = None
    if "appeal_filing" in results:
        links.append("appeal_filing -> appeal_brief")
        filing = results["appeal_filing"].periods.get("period", {})
        previous = filing.get("court_receipt", filing.get("end"))
        if previous and forwarded and forwarded["start"] != previous:
            raise ValueError("inconsistent petition receipt")
    dates = [
        previous,
        forwarded.get("start"),
        forwarded.get("end"),
        reasons.get("start"),
        reasons.get("court_receipt", reasons.get("end")),
        answer.get("start"),
    ]
    known = [d for d in dates if d]
    if known != sorted(known):
        raise ValueError("inconsistent appellate chronology")


def review(raw, as_of, screens, links):
    if not isinstance(raw, dict) or "kind" not in raw or len(raw) < 2:
        raise ValueError("provide remedy kind and review objects")
    kind = raw["kind"]
    for key in raw.keys() - {"kind"}:
        if key not in STAGES or kind not in STAGES[key][1] or not isinstance(raw[key], dict):
            raise ValueError("unsupported appeal stage: " + str(key))
    results = {}
    recusal = screens.get("recusal")
    objection = recusal.findings.get("remedy") if recusal else None
    if objection and ("ruling" in screens or kind != objection):
        raise ValueError("separate the rejected recusal motion from other remedies")
    for key, (fn, _) in STAGES.items():
        if key not in raw and not (key == "challenge" and kind in STAGES[key][1]):
            continue
        name = "appeal_" + key
        if not as_of or not EFFECTIVE <= as_of <= CHECKED:
            results[name] = Appeal(
                as_of, name, "date_review", (), (), ("기준일 검토 필요",), (), {}, {}
            )
            continue
        f = _Facts(name, raw.get(key, {}), as_of)
        f.findings["kind"] = kind
        if kind in JUDGMENTS:
            f.refs.append("357" if kind == "appeal" else "371")
        if key == "challenge" and objection == "immediate" and f.data.get("express") is None:
            f.data["express"] = True
        if key == "challenge" and objection == "judge":
            if f.data.get("subject") not in (None, "unknown", "recusal") or f.data.get("authority") is False:
                raise ValueError("conflicting recusal challenge")
            f.data.update(subject="recusal", authority=True)
        if not results and kind == "appeal" and "disqualification" in screens:
            ground = screens["disqualification"].findings.get("appeal_ground")
            if ground:
                links.append("disqualification -> " + name)
                f.refs.append("361-5")
                f.findings["ground_candidate"] = ground
        if not results and "ruling" in screens:
            forms = {item["form"] for item in screens["ruling"].findings.get("candidates", [])}
            if forms:
                links.append("ruling.candidates -> " + name)
                f.notes.append("앞 단계의 재판 후보와 실제 불복 대상이 일치하는지 확인한다.")
                expected = {
                    "immediate" if form == "dismissal_order" else "appeal" for form in forms
                }
                f.refs.extend(["328", "357"])
                f.check(
                    "remedy_match",
                    "제1심 재판 형식과 불복 수단이 일치하는가?",
                    kind in expected,
                    "328" if "immediate" in expected else "357",
                )
        if key == "brief":
            fn(f, kind, screens, links)
        else:
            fn(f, kind)
        if key == "challenge" and objection:
            links.append("recusal -> appeal_challenge")
            f.refs.append("416" if objection == "judge" else "23")
            if objection == "immediate" and not recusal.findings["automatic_stay"]:
                f.findings["default_stay"] = "no_automatic_stay"
                f.notes.append("제20조 제1항 기각결정에 대한 즉시항고에는 집행정지 효력이 없다.")
        results[name] = f.finish(Appeal)
    _timeline(results, links)
    return results
