"""Review a single offense's time bar, earlier proceedings and possible forms of disposition."""

from datetime import date, timedelta

from .custody import _article
from .evidence_review import EFFECTIVE
from .legal_schema import FactStatus
from .prosecution import CHECKED, IDENTITY, Procedure, _Facts, _date

DAY = timedelta(days=1)
LEGACY = "2020도1153"
SCOPE, HABIT, CHANGE = "2020도3705", "2001도3206", "2001도2902"
OPPOSING, EMPLOYER, PROOF = "2012도4842", "2024도15290", "98도4621"


class Judgment(Procedure):
    knowledge_id = "kr.criminal.judgment"
    title = "공소시효·확정재판의 효력과 재판 형식 검토"
    statutes = {
        **Procedure.statutes,
        **{k: _article(k) for k in "12 13 249 250 251 252 253 253-2 325 326 457".split()},
    }
    precedents = {
        **Procedure.precedents,
        LEGACY: "2007년 개정 전 범죄와 기소 후 15년 기간",
        SCOPE: "포괄일죄의 시간적 범위와 상상적 경합",
        HABIT: "비상습범 확정판결과 뒤에 드러난 상습성",
        CHANGE: "공소사실 변경과 시효기간의 기준",
        OPPOSING: "대향범과 공소시효 정지",
        EMPLOYER: "양벌규정의 사업주와 행위자",
        PROOF: "범죄 증명이 없는 공범의 무죄와 정지 효력",
    }


def _event(value, when):
    day = _date(value)
    if day > when:
        raise ValueError("event after as_of")
    return day


def custody_years(months):
    """Ordinary limitation for a fixed prison term, in calendar years."""
    if type(months) is not int or months <= 0:
        raise ValueError("positive maximum_months required")
    return 10 if months >= 120 else 7 if months >= 60 else 5


def _term(f):
    # Input is the controlling statutory maximum, not the sentence imposed.
    terms = {"death": 25, "life": 15, "fine": 5, "detention": 1, "minor_fine": 1, "confiscation": 1}
    penalty = f.choice(
        "penalty",
        " ".join(terms) + " custody disqualification",
        "병과·선택형 중 무거운 형과 형법상 가중·감경 전 법정형을 확인했는가?",
        "249",
    )
    f.refs.extend(["250", "251"])
    if penalty in ("custody", "disqualification"):
        m = f.data.pop("maximum_months", None)
        if m is None:
            f.check("maximum_months", "법정형의 장기는 몇 개월인가?", None, "249")
            return None
        if type(m) is not int or m <= 0:
            raise ValueError("positive maximum_months required")
        f.findings["maximum_months"] = m
        if penalty == "custody":
            return custody_years(m)
        return 5 if m >= 120 else 3 if m >= 60 else 1
    if penalty == "death":
        killing = f.flag("killing", "사람을 살해한 범죄인가?", "253-2", False)
        if killing is None:
            return None
        if killing:
            aider = f.flag("aider", "종범에 해당하는가?", "253-2", False)
            if aider is not True:
                if aider is False:
                    f.findings["exclusion"] = "253-2"
                    f.hold = "exclusion_review"
                return None
    return terms.get(penalty)


def _intervals(f, field, start, stop):
    """Consume reviewed half-open stays. Do not infer intent from travel alone."""
    items = f.data.pop(field, None)
    if items is None:
        f.check(
            field, "정지 사유와 기간을 모두 확인했는가? 없으면 빈 배열로 표시한다.", None, "253"
        )
        return None
    if not isinstance(items, list):
        raise ValueError(field)
    spans = []
    incomplete = False
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(field)
        row = item.copy()
        kind = row.pop("kind", None)
        a = _event(row.pop("start", None), f.when)
        b = _event(row["resume"], f.when) if row.get("resume") is not None else None
        row.pop("resume", None)
        if a < start or a > stop or (b and b < a):
            raise ValueError("stay outside clock")
        if field == "trial_stays" and kind != "abroad":
            raise ValueError("only reviewed foreign absence on trial clock")
        key = f"{field}_{i}"
        basis = "253"
        applies = True
        if kind == "abroad":
            applies = row.pop("evasion", None)
            if applies is not None and type(applies) is not bool:
                raise ValueError("evasion")
            question = "해당 국외 체류에 형사처분을 면할 목적이 있었는가?"
        elif kind == "accomplice":
            relation = row.pop("relation", "unknown")
            if relation not in ("joint", "opposing", "employer", "unproven", "unknown"):
                raise ValueError("relation")
            f.refs.extend([OPPOSING, EMPLOYER, PROOF])
            applies = None if relation == "unknown" else relation == "joint"
            if applies and f.findings["joint"] is False:
                raise ValueError("accomplice conflicts with joint")
            question = "공범 기소에 따른 정지 효력이 이 사람에게도 미치는가?"
        elif kind in ("dismissal", "jurisdiction"):
            if b is None:
                raise ValueError("previous indictment requires final disposition date")
            question = "종전 기소부터 공소기각·관할위반 재판의 확정까지인가?"
        elif kind == "petition":
            basis = "262-4"
            question = "재정신청일부터 재정결정 확정까지인가?"
        else:
            raise ValueError("unknown stay")
        if row:
            raise ValueError("inapplicable stay fields")
        f.check(key, question, applies, basis, False)
        if applies is None:
            incomplete = True
        elif applies:
            spans.append((a, b))
    return None if incomplete else spans


def _clock(start, years, stop, spans):
    # The first day counts. Do not roll over a Saturday, Sunday or holiday.
    try:
        base = start.replace(year=start.year + years) - DAY
    except ValueError:  # 29 February has no corresponding date
        base = date(start.year + years, 2, 28)
    due = base
    cursor = start
    ongoing = False
    ignored = 0
    for a, b in sorted(spans, key=lambda pair: pair[0]):
        if a > due:
            ignored += 1
            continue
        ongoing |= b is None or b > stop
        until = min(b or stop + DAY, stop + DAY)
        due += max(timedelta(), until - max(a, cursor))
        cursor = max(cursor, until)
    return dict(
        start=start.isoformat(),
        years=years,
        assessed_on=stop.isoformat(),
        nominal_last_day=base.isoformat(),
        suspended_days=(due - base).days,
        after_expiry=ignored,
        last_day=None if ongoing else due.isoformat(),
        status=(
            "suspended"
            if ongoing
            else "expired" if stop > due else "last_day" if stop == due else "running"
        ),
    )


def _limitation(f, prosecution, links):
    f.refs.extend(["66", "249", "252", "253"])
    years = _term(f)
    end = f.data.pop("ended", None)
    start = _event(end, f.when) if end is not None else None
    f.check("ended", "해당 범죄행위의 종료일을 확인했는가?", True if start else None, "252")
    joint = f.flag("joint", "공범의 최종행위 종료일을 적용하는가?", "252", False)
    f.findings["joint"] = joint
    if joint:
        last = f.data.pop("last_act", None)
        last = _event(last, f.when) if last is not None else None
        if start and last and last < start:
            raise ValueError("last act precedes own act")
        f.check(
            "last_act", "전체 공범 중 최종행위 종료일은 언제인가?", True if last else None, "252"
        )
        start = last
    # A verified temporal-law choice is required even when ordinary arithmetic is available.
    ordinary = f.flag(
        "ordinary_law",
        "구법·부칙과 특별법을 검토해 입력한 일반 시효 규정을 적용할 수 있는가?",
        "249",
        False,
    )
    if ordinary is False:
        f.hold = "special_law_review"
    elif end and end < EFFECTIVE and ordinary is None:
        f.transition = True
    legacy = bool(end and end < "2007-12-21")
    if legacy:
        f.refs.append(LEGACY)
        f.transition = True
        f.notes.append("2007년 개정 전 범죄는 구법으로 검토한다. 기소 후 15년 계산은 참고용이다.")
    if "amendment" in prosecution:
        links.append("amendment -> limitation")
        f.flag(
            "revised_penalty", "변경·인정될 공소사실의 법정형과 당초 기소일을 확인했는가?", CHANGE
        )
    actual = f.data.pop("charged", None)
    charged = _event(actual, f.when) if actual is not None else None
    petition = prosecution.get("petition", {})
    spans = f.data.get("stays")
    if "petition" in prosecution:
        if actual and petition.get("result") in ("pending", "withdrawn"):
            raise ValueError("separate subsequent prosecution from petition")
        f.refs.append("262-4")
        filed = (petition.get("filing") or {}).get("end")
        if petition.get("result") == "granted":
            decided = (petition.get("court_decision") or {}).get("end")
            if decided and actual and actual < decided:
                raise ValueError("actual indictment before grant")
            charged = _event(decided, f.when) if decided else None
            f.check(
                "grant_date",
                "공소시효상 기소일인 공소제기결정일을 확인했는가?",
                True if charged else None,
                "262-4",
            )
            f.findings["actual_charge"] = actual
            links.append("petition.granted -> limitation.charged")
        if filed and isinstance(spans, list):
            matches = [
                s
                for s in spans
                if isinstance(s, dict) and s.get("kind") == "petition" and s.get("start") == filed
            ]
            if len(matches) > 1 or (
                matches
                and petition.get("result") == "pending"
                and matches[0].get("resume") is not None
            ):
                raise ValueError("conflicting petition intervals")
            if not matches and petition.get("result") in ("granted", "pending"):
                f.data["stays"] = [
                    *spans,
                    dict(
                        kind="petition",
                        start=filed,
                        resume=charged.isoformat() if charged else None,
                    ),
                ]
            elif not matches:
                f.check(
                    "petition_stay",
                    "재정신청과 결정 확정 사이의 정지 기간을 확인했는가?",
                    None,
                    "262-4",
                )
            elif petition.get("result") == "granted" and matches[0].get("resume") != (
                charged.isoformat() if charged else None
            ):
                raise ValueError("petition stay conflicts with grant")
        else:
            f.check(
                "petition_stay",
                "재정신청과 결정 확정 사이의 정지 기간을 확인했는가?",
                None,
                "262-4",
            )
    disposition = prosecution.get("disposition", {})
    if disposition.get("decision") == "indicted":
        decision_day = (disposition.get("decision_time") or {}).get("end") or (
            disposition.get("notice") or {}
        ).get("start")
        if actual and decision_day and actual != decision_day:
            raise ValueError("inconsistent indictment date")
        if decision_day:
            charged = _event(decision_day, f.when)
            links.append("disposition.indicted -> limitation.charged")
    elif disposition.get("decision") == "nonprosecution" and actual and not petition:
        raise ValueError("separate the later indictment")
    if (
        "charge" in prosecution
        or "amendment" in prosecution
        or disposition.get("decision") == "indicted"
    ):
        f.check("charge_date", "당초 기소일을 확인했는가?", True if charged else None, "253")
    stop = charged or f.when
    if start and stop < start:
        raise ValueError("charged before completion")
    f.findings["charge_for_clock"] = charged.isoformat() if charged else None
    stays = _intervals(f, "stays", start or date.min, stop)
    if (
        not legacy
        and years
        and start
        and joint is not None
        and stays is not None
        and ordinary is True
    ):
        f.periods["ordinary"] = _clock(start, years, stop, stays)
    if charged:
        f.notes.append(
            "일반 시효 계산은 기소 직전까지의 비교다. 이후의 재판 계속 기간은 별도 검토한다."
        )
        pending = f.flag(
            "unresolved", "기소 후 판결이 확정되지 않은 채 재판이 계속 중인가?", "249", False
        )
        if pending:
            trial = _intervals(f, "trial_stays", charged, f.when)
            if trial is not None and ordinary is True and years and end:
                f.periods["trial"] = _clock(charged, 15 if legacy else 25, f.when, trial)
    if f.hold or f.transition or f.risks or any(c.status == FactStatus.MISSING for c in f.checks):
        return
    if any(clock["status"] == "expired" for clock in f.periods.values()):
        f.hold = "expiry_review"
    elif any(clock["status"] == "last_day" for clock in f.periods.values()):
        f.hold = "boundary_review"


def _prior(f):
    kind = f.choice(
        "kind",
        "pending conviction acquittal summary procedural foreign notice discipline",
        "선행 절차와 확정재판의 종류는 무엇인가?",
        "326",
    )
    same = f.flag("same_person", "전후 사건의 피고인이 같은 사람인가?", "248", False)
    f.findings["effect"] = "undetermined"
    if same is False:
        f.findings["effect"] = "different_person"
        return
    if kind in ("procedural", "foreign", "notice", "discipline"):
        f.hold = "special_effect_review"
        f.notes.append(
            "형식재판, 외국판결, 범칙금 납부, 징벌을 국내 실체 확정판결과 동일시하지 않는다. 개별 근거와 효력을 확인한다."
        )
        return
    relation = f.choice(
        "relation",
        "same ideal continuous habitual distinct",
        "행위와 규범적 요소를 고려할 때 두 사건은 어떤 관계인가?",
        IDENTITY,
    )
    if relation == "distinct":
        f.findings["effect"] = "different_facts"
        return
    if kind == "pending":
        f.refs.extend(["12", "13", "327", "328"])
        venue = f.choice(
            "venue",
            "same barred other",
            "같은 법원에 다시 기소했는가, 제12·13조에 따라 재판할 수 없는 법원인가?",
            "327",
        )
        if (
            same
            and relation not in ("unknown", "continuous", "habitual")
            and venue in ("same", "barred")
        ):
            f.findings["effect"] = "duplicate" if venue == "same" else "competing_courts"
            f.hold = "pendency_review"
        else:
            f.hold = "scope_review"
        return
    if kind == "summary":
        f.refs.append("457")
    final = f.flag("final", "선행 판결 또는 약식명령이 확정되었는가?", "326", False)
    if relation in ("continuous", "habitual", "ideal"):
        f.refs.append(SCOPE)
    if relation in ("continuous", "habitual"):
        if relation == "habitual":
            habitual = f.flag(
                "prior_habitual",
                "종전 사건도 상습범으로 기소되어 상습범으로 판단되었는가?",
                HABIT,
                False,
            )
        else:
            habitual = True
        cutoff = f.data.pop("cutoff", None)
        act = f.data.pop("other_act", None)
        for key, raw, question in [
            (
                "cutoff",
                cutoff,
                (
                    "약식명령 발령일은 언제인가?"
                    if kind == "summary"
                    else "최종 사실심 선고일은 언제인가?"
                ),
            ),
            ("other_act", act, "추가 범행일은 언제인가?"),
        ]:
            if raw is not None:
                _event(raw, f.when)
            f.check(key, question, True if raw else None, SCOPE)
        before = None
        if cutoff and act:
            before = (
                act < cutoff
                if act != cutoff
                else f.flag("before", "같은 날 선고·발령 전에 범행했는가?", SCOPE, False)
            )
        f.findings.update(cutoff=cutoff, other_act=act, before=before)
        if before is False or habitual is False:
            f.findings["effect"] = "no_extension"
            return
        if before is None or habitual is None or kind == "acquittal":
            f.hold = "scope_review"
            return
    if final is False:
        f.hold = "pendency_review"
    elif same and final and relation != "unknown" and kind != "unknown":
        f.findings["effect"] = "prior_final"
        f.hold = "res_judicata_review"


# Keys identify review hypotheses. Never choose a winner among competing grounds.
GROUNDS = {
    "326": ("prior_final", "general_amnesty", "expiry", "penalty_abolished"),
    "327": (
        "no_jurisdiction",
        "grave_illegality",
        "abuse",
        "duplicate",
        "unlawful_refiling",
        "complaint_withdrawn",
        "opposition",
        "invalid_prosecution",
    ),
    "328": ("charge_withdrawn", "death_or_dissolution", "competing_courts", "no_alleged_offense"),
}
FORMS = {"326": "menso", "327": "dismissal_judgment", "328": "dismissal_order"}


def _ruling(f, screens, prosecution, links, requested):
    specified = "grounds" in f.data
    grounds = f.data.pop("grounds", [])
    known = {g for group in GROUNDS.values() for g in group}
    if not isinstance(grounds, list) or not all(isinstance(g, str) and g in known for g in grounds):
        raise ValueError("invalid grounds")
    selected = dict.fromkeys(grounds)

    def include(source, reason):
        selected[reason] = None
        links.append(source + " -> ruling." + reason)

    for name in ("jurisdiction", "joinder"):
        if name in screens and "ruling" in screens[name].findings:
            include(name, screens[name].findings["ruling"])
    if "jurisdiction" in screens and "no_jurisdiction" in selected:
        if screens["jurisdiction"].findings.get("power") in ("ordinary", "military"):
            raise ValueError("conflicting judicial power")
    if "prior" in screens:
        effect = screens["prior"].findings["effect"]
        if effect in ("prior_final", "duplicate", "competing_courts"):
            include("prior", effect)
        if any(
            k in selected and k != effect for k in ("prior_final", "duplicate", "competing_courts")
        ):
            raise ValueError("prior effect conflicts with grounds")
    if "limitation" in screens:
        if screens["limitation"].route == "expiry_review":
            include("limitation", "expiry")
        elif "expiry" in selected:
            raise ValueError("unconfirmed expiry")
    complaint = prosecution.get("complaint", {})
    if "complaint" in screens:
        c = screens["complaint"]
        if (
            c.findings.get("condition") == "withdrawal_review"
            and complaint.get("effective_expression") is True
        ):
            include(
                "complaint",
                "opposition" if complaint["offense"] == "against_will" else "complaint_withdrawn",
            )
        if "complaint_absent" in c.risks or "before_charge" in c.risks:
            include("complaint", "invalid_prosecution")
    if "charge" in screens:
        charge = screens["charge"]
        if prosecution["charge"].get("duplicate") is False and "duplicate" in selected:
            raise ValueError("conflicting duplicate status")
        if "duplicate" in charge.risks:
            if "prior" in screens and screens["prior"].findings["effect"] != "duplicate":
                raise ValueError("inconsistent prior and duplicate charge")
            include("charge", "duplicate")
        if "new_evidence" in charge.risks:
            include("charge", "unlawful_refiling")
        elif charge.findings.get("withdrawal") and prosecution["charge"].get("refiled") is False:
            include("charge", "charge_withdrawn")
    if "charge_withdrawn" in selected and "unlawful_refiling" in selected:
        raise ValueError("separate withdrawal and later refiling")
    if "joinder" in screens:
        pending = screens["joinder"].findings
        if pending.get("relation") == "identical":
            if "prior_final" in selected:
                raise ValueError("separate pending and final proceedings")
            if ("duplicate" in selected or "competing_courts" in selected) and not pending.get(
                "ruling"
            ):
                raise ValueError("check the court barred from trying this case")
    if "duplicate" in selected and "competing_courts" in selected:
        raise ValueError("conflicting venues")
    if "prior_final" in selected and ("duplicate" in selected or "competing_courts" in selected):
        raise ValueError("separate pending and final proceedings")
    if "unlawful_refiling" in selected:
        f.refs.append("329")
    if "competing_courts" in selected:
        f.refs.extend(["12", "13"])
    if "penalty_abolished" in selected:
        f.refs.append("325")
        f.notes.append(
            "경과규정과 형 폐지 여부를 확인하고 위헌결정의 소급효 및 무죄 사유와 구별한다."
        )
    if "general_amnesty" in selected:
        f.notes.append("일반사면의 적용 범위를 확인하고 특별사면과 구별한다.")
    if "no_alleged_offense" in selected:
        f.refs.append("325")
        f.notes.append(
            "공소장 자체에 범죄사실이 없는 경우와 심리 결과 증명이 없는 경우를 구별한다."
        )
    candidates = []
    for article, group in GROUNDS.items():
        for n, ground in enumerate(group, 1):
            if ground in selected:
                f.refs.append(article)
                candidates.append(
                    dict(form=FORMS[article], article=article, number=n, ground=ground)
                )
    f.findings["candidates"] = candidates
    if not candidates:
        f.refs.extend(GROUNDS)
        if requested:
            f.check(
                "grounds", "검토할 별도 사유를 모두 입력했는가?", specified or None, "326", False
            )
    elif len({item["form"] for item in candidates}) > 1:
        f.hold = "competing_forms_review"
    else:
        f.hold = candidates[0]["form"] + "_review"


def review(raw, as_of, screens, prosecution, links):
    if (
        not isinstance(raw, dict)
        or not raw
        or set(raw) - {"limitation", "prior", "ruling"}
        or not all(isinstance(v, dict) for v in raw.values())
    ):
        raise ValueError("provide named judgment stage objects")
    if not as_of or not EFFECTIVE <= as_of <= CHECKED:
        return {
            k: Judgment(as_of, k, "date_review", (), (), ("기준일 검토 필요",), (), {}, {})
            for k in raw
        }
    results = {}
    for name in ("limitation", "prior", "ruling"):
        if name not in raw and name != "ruling":
            continue
        f = _Facts(name, raw.get(name, {}), as_of)
        if name == "limitation":
            _limitation(f, prosecution, links)
        elif name == "prior":
            _prior(f)
        else:
            _ruling(f, {**screens, **results}, prosecution, links, name in raw)
        results[name] = f.finish(Judgment)
    return results
