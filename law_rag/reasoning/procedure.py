"""Procedural acts, service, time limits, decisions and costs for one proceeding."""

from copy import deepcopy
from datetime import datetime, timedelta

from .custody import _article
from .evidence_review import EFFECTIVE
from .prosecution import CHECKED, Procedure, _Facts, _date, _calendar_end

ARTICLES = """22 26 32 35 36 37 38 39 40 41 42 43 44 45 46 47 48 51 52 53 54 55 56
56-2 57 58 59 59-2 59-3 60 61 62 63 64 65 66 67 146 163 186 187 188 189 190 191 192
193 194 194-2 194-3 194-4 200-2 200-4 214-2 236 254 266 269 277 318 318-4 323 325 327 343 345 349 361-2
378 400 401 406 415 452 453""".split()
DAY = timedelta(days=1)


class Process(Procedure):
    knowledge_id = "kr.criminal.procedure"
    title = "소송행위·서류·송달·기간·재판 및 소송비용 검토"
    statutes = {k: _article(k) for k in ARTICLES}
    statutes.update(
        {
            "procedure-rule-25": (
                "형사소송규칙 제25조",
                "https://www.law.go.kr/법령/형사소송규칙/제25조",
            ),
            "procedure-rule-43": (
                "형사소송규칙 제43조",
                "https://www.law.go.kr/법령/형사소송규칙/제43조",
            ),
            "jury-8": (
                "국민의 형사재판 참여에 관한 법률 제8조",
                "https://www.law.go.kr/법령/국민의형사재판참여에관한법률/제8조",
            ),
        }
    )
    precedents = {
        "95모49": "절차형성적 소송행위의 착오와 귀책사유",
        "2017모1377": "변호인 명의 재항고와 선임신고 시기",
        "2010도17052": "공소장 서명·기명날인 흠결과 추완",
        "2012도1225": "국민참여재판 의사 확인 누락과 항소심의 치유 요건",
        "2006도3892": "공시송달 전 연락처 등 소재 탐지",
        "2005모507": "공시송달과 상소권회복 사유",
        "2009도7436": "공소장일본주의 위반과 이의 시기",
    }


def _event(f, key, prompt, ref):
    value = f.data.pop(key, None)
    f.check(key, prompt, True if value is not None else None, ref)
    if value is None:
        return None
    day = _date(value)
    if day > f.when:
        raise ValueError("event after review: " + key)
    if day < _date(EFFECTIVE):
        f.transition = True
    f.findings[key] = value
    return day


def _act(f):
    kind = f.choice(
        "kind",
        "indictment mistake counsel jury recusal prejudice copy witness proxy",
        "문제된 행위나 절차상 흠결은 무엇인가?",
        "36",
    )
    if kind == "indictment":
        filed = f.flag("filed", "검사가 관할 법원에 공소장을 실제로 제출했는가?", "254")
        if filed is False:
            f.hold = "formation_review"
            f.notes.append("공소장 자체의 미제출과 제출된 서류의 서명 흠결을 분리한다.")
        elif filed and f.flag("signed", "기명날인 또는 서명이 있는가?", "57", False) is False:
            cured = f.flag(
                "supplemented", "기소 검사가 누락된 서명 등을 보완했는가?", "2010도17052"
            )
            f.refs.append("327")
            f.hold = "supplement_review" if cured else "form_defect_review"
            f.notes.append(
                "추완 주체와 시점을 확인한다. 구법상 제327조 제2호는 현행 조문과 다시 대조한다."
            )
    elif kind == "mistake":
        f.refs.append("349")
        f.flag("material", "착오가 절차형성적 의사결정에 영향을 미쳤는가?", "95모49")
        f.flag("without_fault", "행위자와 대리인이 책임질 수 없는 착오인가?", "95모49")
        f.notes.append("상소포기 등의 효력과 상소권회복 사유는 각각 확인한다.")
    elif kind == "counsel":
        f.refs.extend(["32", "406", "415"])
        f.flag("in_name", "변호인 명의로 제출한 재항고장인가?", "2017모1377")
        f.flag(
            "timely_appointment",
            "해당 심급의 선임신고서가 법정기간 안에 제출되었는가?",
            "2017모1377",
        )
    elif kind == "jury":
        f.refs.append("jury-8")
        if (
            f.flag(
                "asked", "대상 사건 제1심에서 참여재판 희망 의사를 확인했는가?", "2012도1225", False
            )
            is False
        ):
            checks = [
                f.flag(k, p, "2012도1225")
                for k, p in (
                    ("informed", "항소심에서 충분히 안내했는가?"),
                    ("time", "숙고할 시간을 충분히 주었는가?"),
                    ("declined", "참여재판을 원하지 않는다고 밝혔는가?"),
                    ("waived", "제1심의 절차상 위법을 다투지 않을 의사를 명백히 표시했는가?"),
                )
            ]
            f.hold = "cure_candidate" if all(checks) else "jury_defect_review"
    elif kind == "recusal":
        if f.flag("pause", "정지의무가 있는 경우인가?", "22", False):
            f.flag("stopped", "정지 중 본안의 심리·증거조사를 중단했는가?", "22")
            f.notes.append("위반한 개별 행위와 이후 기피재판 경과를 확인한다.")
    elif kind == "prejudice":
        timely = f.flag("objected", "예단 유발 기재에 대해 적시에 이의했는가?", "2009도7436", False)
        if timely is False:
            f.flag(
                "advanced",
                "실체 파악에 지장 없이 증거조사를 마치고 심증 형성에 이르렀는가?",
                "2009도7436",
                False,
            )
        f.hold = "objection_review"
    elif kind == "copy":
        if f.flag("served", "공소장 부본이 적법하게 송달되었는가?", "266", False) is False:
            f.flag("defense", "공소사실을 알고 방어할 기회가 있었는가?", "266")
            f.flag("objected", "피고인 측이 이의했는가?", "266", False)
            f.hold = "notice_defect_review"
    elif kind == "witness":
        if f.flag("notice", "신문에 참여할 기회를 주었는가?", "163", False) is False:
            f.flag("consent", "신문조서의 증거 사용에 동의했는가?", "318", False)
            f.hold = "participation_review"
            f.notes.append("신문행위의 효력과 조서의 증거 사용을 각각 확인한다.")
    elif kind == "proxy":
        task = f.choice(
            "task",
            "complaint testimony attendance incapable",
            "고소 취소·증언·출석·의사무능력자의 대리 중 어느 경우인가?",
            "26",
        )
        if task != "unknown":
            ref = {"complaint": "236", "testimony": "146", "attendance": "277", "incapable": "26"}[
                task
            ]
            f.check(
                "delegable",
                "본인이 직접 진술할 증언과 법정 대리 허용 사유를 구분했는가?",
                task != "testimony",
                ref,
            )
            if task != "testimony":
                f.flag("authorized", "해당 조항의 개별 요건과 대리권이 확인되는가?", ref)


def _documents(f):
    kind = f.choice(
        "kind",
        "official private examination publication copy",
        "서류의 작성자·작성 또는 공개 방식은?",
        "47",
    )
    if kind in ("official", "private"):
        ref = "57" if kind == "official" else "59"
        f.flag("dated", "작성일과 필요한 소속공무소 표시가 있는가?", ref)
        f.flag("signature", "기명날인·서명 또는 허용된 대체 방식인가?", ref)
        if kind == "official":
            f.flag("pages", "간인 또는 이에 준하는 조치가 있는가?", "57")
            f.flag(
                "edits",
                "문자 변개가 없고 삽입·삭제 등의 날인, 자수와 원문 보존 요건을 지켰는가?",
                "58",
            )
    elif kind == "examination":
        f.flag("author", "참여한 법원사무관등이 작성했는가?", "48")
        f.flag("entries", "진술과 필수 사항, 읽어주기와 증감변경 절차를 확인했는가?", "48")
        f.refs.append("52")
    elif kind == "publication":
        if f.flag("before", "공판 개정 전 공개인가?", "47", False):
            f.flag("justified", "공익상 필요 등 상당한 이유가 있는가?", "47")
    elif kind == "copy":
        f.flag("eligible", "청구권과 비용 납입을 확인했는가?", "45")
        f.flag("source", "원본 또는 부득이한 사유가 있는 등본에 따라 작성했는가?", "46")


def _access(f):
    kind = f.choice(
        "kind",
        "pending final_file final_judgment",
        "계속 중 기록·재판확정기록·확정 판결서등 중 어느 자료인가?",
        "35",
    )
    if kind == "pending":
        actor = f.choice(
            "actor", "party delegate other", "피고인·변호인 또는 제35조 제2항의 관계인인가?", "35"
        )
        if actor == "delegate":
            f.flag("mandate", "위임장 및 신분관계를 증명하는 문서를 제출했는가?", "35")
        elif actor == "other":
            f.hold = "separate_access_basis"
        f.flag("safety", "사건관계인의 안전과 개인정보 보호 필요를 검토했는가?", "35")
    elif kind in ("final_file", "final_judgment"):
        file = kind == "final_file"
        ref = "59-2" if file else "59-3"
        f.findings["custodian"] = "prosecution_office" if file else "court"
        if file:
            f.flag("purpose", "권리구제·학술연구 또는 공익 목적이 있는가?", ref)
        else:
            f.flag("protected", "공개 전 개인정보 보호조치를 했는가?", ref)
        if f.flag("restricted", "열람·복사를 제한했는가?", ref, False):
            f.flag("reason", "열람 제한의 법정 사유를 확인했는가?", ref)
            f.flag("interest", "소송관계인·이해관계 있는 제3자의 정당한 사유를 검토했는가?", ref)
            if file:
                f.flag("notified", "제한 사유를 명시해 통지했는가?", ref)
            f.findings["review_forum"] = "corresponding_court" if file else "holding_court"
            f.hold = "access_restriction_review"


def _minutes(f):
    kind = f.choice(
        "issue",
        "preparation access proof recording",
        "공판조서 작성·열람·증명력 또는 녹음물 문제인가?",
        "51",
    )
    if kind == "preparation":
        f.flag("entries", "공판기일의 필수 사항과 진술자 요청을 반영했는가?", "51")
        f.refs.append("52")
        f.flag("signatures", "재판장·참여사무관등의 기명날인·서명 또는 법정 대체가 있는가?", "53")
        f.flag("report", "신속히 정리하고 다음 기일에 주요 사항을 고지했는가?", "54")
        if f.flag("objection", "변경청구나 이의가 있었는가?", "54", False):
            f.flag("attached", "신청 취지와 재판장 의견을 담은 조서를 첨부했는가?", "54")
    elif kind == "access":
        if f.flag("requested", "피고인이 열람·등사 또는 읽지 못해 낭독을 청구했는가?", "55", False):
            if f.flag("granted", "청구에 응했는가?", "55") is False:
                f.findings["bar"] = "conviction_use"
                f.hold = "minutes_use_review"
    elif kind == "proof":
        f.flag("procedural", "공판기일의 소송절차로서 조서에 기재된 사항인가?", "56")
        f.notes.append("절차 사실의 증명과 진술 내용의 진실성을 구분한다.")
    elif kind == "recording":
        f.flag("request", "신청에 따른 속기·녹음·영상녹화 또는 특별사정을 확인했는가?", "56-2")
        f.flag("separate", "공판조서와 별도로 보관했는가?", "56-2")


def _public(f):
    ground = f.choice(
        "ground", "unknown_location beyond", "소재불명 또는 재판권이 미치지 않는 장소인가?", "63"
    )
    if ground == "unknown_location":
        f.flag("searched", "기록에 나타난 주소·전화 등 가능한 소재 확인을 다했는가?", "2006도3892")
    elif ground == "beyond":
        f.flag("no_other", "다른 방법으로 송달할 수 없는가?", "63")
    f.flag("ordered", "법원이 직권으로 공시송달을 명하는 결정을 했는가?", "procedure-rule-43")
    f.flag("posted", "법원사무관등의 서류 보관과 법원게시장 공시가 있었는가?", "64")
    first = f.flag("first", "최초 공시송달인가?", "64", False)
    posted = _event(f, "posting", "공시일은 언제인가?", "64")
    if posted and first is not None:
        days = 14 if first else 5
        f.refs.append("66")
        nominal = posted + days * DAY
        f.findings.update(wait_days=days, nominal_last_day=nominal.isoformat())
        f.notes.append(
            "공시일과 기간 경과 후 효력발생일을 구분한다. 공휴일·특칙을 확인한 실제 효력일만 후속 절차에 사용한다."
        )
        return nominal


def _service(f):
    document = f.choice(
        "document",
        "indictment summons summary record_notice judgment_copy other",
        "송달 문서의 종류는?",
        "65",
    )
    method = f.choice(
        "method",
        "personal postal agent public prosecutor special",
        "직접·우편·영수인·공시·검사·특별송달 중 어느 방식인가?",
        "65",
    )
    nominal = None
    if method == "public":
        nominal = _public(f)
    elif method == "postal":
        f.flag("unreported", "신고의무자의 미신고에 따른 제61조 우편송달인가?", "61")
        f.flag("arrived", "우편물이 실제 도달했는가? 발송일은 사용하지 않는다.", "61")
    elif method == "agent":
        f.flag("free", "신체구속을 당하지 않은 경우인가?", "60")
        f.flag("registered", "법원 소재지 영수인을 선임하고 연명한 서면으로 신고했는가?", "60")
        f.flag("same_area", "같은 지역의 심급법원에 대한 신고인가?", "60")
    elif method == "prosecutor":
        f.flag("office", "검사 소속 각급 공소청 또는 지청에 송부했는가?", "62")
    elif method == "personal":
        f.flag("recipient", "준용 규정상 적법한 수령인과 장소인가?", "65")
    elif method == "special":
        f.hold = "special_service_review"
        f.notes.append("전자송달·수용자 송달 등은 개별 특칙을 대조한 후 별도 입력한다.")
    if document in ("indictment", "summons"):
        f.refs.append("266" if document == "indictment" else "269")
        if method == "prosecutor":
            raise ValueError("expected service on defense")
    if document == "summary":
        f.refs.append("452")
    elif document == "record_notice":
        f.refs.extend(["361-2", "378"])
    elif document == "judgment_copy":
        f.refs.append("343")
        f.notes.append("판결서 등본 송달일을 판결 선고일로 대체하지 않는다.")
    if method in ("special", "unknown"):
        return
    effective = _event(
        f, "effective", "확인된 송달 효력발생일은 언제인가?", "64" if method == "public" else "65"
    )
    if effective and nominal and effective <= nominal:
        raise ValueError("public service before statutory wait elapsed")
    if document in ("indictment", "summons") and "hearing" in f.data:
        ref = "266" if document == "indictment" else "269"
        hearing = _event(f, "hearing", "실제 첫 공판기일은 언제인가?", ref)
        if hearing and effective:
            gap = (hearing - effective).days
            if gap < 0:
                raise ValueError("service after first hearing")
            f.findings["calendar_gap"] = gap
            if document == "indictment":
                f.check("lead", "첫 공판기일 전 5일까지 부본이 송달되었는가?", gap >= 5, ref)
                f.flag("prompt", "공소제기 후 지체 없이 송달했는가?", ref)
            elif gap <= 5:
                f.flag(
                    "unopposed",
                    "소환 후 5일의 유예기간이 부족한 경우 피고인이 이의하지 않았는가?",
                    ref,
                )
            f.notes.append("첫 기일 기준 달력상 간격이다. 적용 특례 및 실제 방어 기회를 대조한다.")


def _time(value):
    if not isinstance(value, str):
        raise ValueError("expected local ISO time")
    moment = datetime.fromisoformat(value)
    if value != moment.isoformat(timespec="seconds") or moment.tzinfo is not None:
        raise ValueError("expected YYYY-MM-DDTHH:MM:SS in Korea")
    return moment


def _warrant(f, start, end):
    f.refs.extend(["200-2", "200-4", "214-2"])
    review = f.data.pop("review", None)
    if review is None:
        f.check("review", "체포적부심 불산입 구간 또는 해당 없음이 확인되는가?", None, "214-2")
        return
    excluded = timedelta()
    if review is not False:
        if not isinstance(review, dict) or set(review) != {"received", "returned"}:
            raise ValueError("expected a single completed review")
        received, returned = _time(review["received"]), _time(review["returned"])
        if not start <= received <= returned or returned.date() > f.when or end and returned > end:
            raise ValueError("invalid review interval")
        if received > start + timedelta(hours=48):
            raise ValueError("review after basic deadline")
        excluded = returned - received
        f.findings.update(received=received.isoformat(), returned=returned.isoformat())
    f.findings["excluded_seconds"] = int(excluded.total_seconds())
    if end:
        f.findings["elapsed_seconds"] = int((end - start).total_seconds())
        f.findings["counted_seconds"] = int((end - start - excluded).total_seconds())
    return excluded


def _duration(f):
    kind = f.choice(
        "kind",
        "ordinary custody limitation warrant",
        "통상 기간·구속기간·시효·체포 후 영장청구 중 어느 기간인가?",
        "66",
    )
    unit = f.choice("unit", "hours days months years", "시간·일·월·연 중 어느 단위인가?", "66")
    count = f.data.pop("count", None)
    if count is not None and (type(count) is not int or count <= 0):
        raise ValueError("positive integer period required")
    f.check("count", "법정 기간의 길이가 확인되는가?", True if count else None, "66")
    f.findings["count"] = count
    if kind == "warrant" and (unit not in ("hours", "unknown") or count not in (None, 48)):
        raise ValueError("expected a 48 hour warrant clock")
    if kind == "ordinary" and f.flag(
        "extension", "거리·교통통신 등에 따른 기간 연장 특례가 있는가?", "67", False
    ):
        f.hold = "extension_review"
        f.notes.append("표시 기간은 특례 적용 전 기본값이다.")
    if not count or "unknown" in (unit, kind):
        return
    if unit == "hours":
        raw = f.data.pop("period", None)
        if raw is None:
            f.check("period", "시작과 종료 시각은 언제인가?", None, "66")
            return
        if not isinstance(raw, dict) or set(raw) - {"start", "end"}:
            raise ValueError("invalid hourly period")
        start = _time(raw.get("start"))
        end = _time(raw["end"]) if raw.get("end") is not None else None
        if start.date() > f.when or (end and (end < start or end.date() > f.when)):
            raise ValueError("invalid chronology")
        excluded = _warrant(f, start, end) if kind == "warrant" else timedelta()
        if excluded is None:
            return
        due = start + timedelta(hours=count) + excluded
        if start.date() < _date(EFFECTIVE):
            f.transition = True
        within = end <= due if end else None
        f.periods["period"] = dict(
            start=start.isoformat(),
            end=end.isoformat() if end else None,
            nominal=due.isoformat(),
            within_period=within,
        )
        f.check("period", "기산 시각부터 연속 계산한 기본시간 안인가?", within, "66")
        f.notes.append("시간은 즉시 기산한다. 특례·불산입 시간과 실제 만료 시각은 별도로 확인한다.")
        if kind == "ordinary" and due.weekday() >= 5:
            f.hold = "hourly_deadline_review"
        return
    days = count if unit == "days" else 0
    months = count * (12 if unit == "years" else 1) if not days else 0
    if kind == "ordinary":
        f.period(
            "period", "초일을 빼고 말일을 보정한 기본기간 안인가?", "66", days=days, months=months
        )
        return
    f.notes.append(
        "시효·구속기간의 초일을 산입하고 말일을 연장하지 않는다. 정지·갱신·불산입은 별도 검토한다."
    )
    raw = f.data.pop("period", None)
    if raw is None:
        f.check("period", "기간의 시작과 끝을 확인했는가?", None, "66")
        return
    if not isinstance(raw, dict) or set(raw) - {"start", "end"}:
        raise ValueError("invalid inclusive period")
    start = _date(raw.get("start"))
    end = _date(raw["end"]) if raw.get("end") is not None else None
    if start > f.when or (end and not start <= end <= f.when):
        raise ValueError("invalid chronology")
    if start < _date(EFFECTIVE):
        f.transition = True
    due = _calendar_end(start - DAY, months) if months else start + DAY * (days - 1)
    within = end <= due if end else None
    f.periods["period"] = dict(
        start=start.isoformat(),
        end=end.isoformat() if end else None,
        nominal=due.isoformat(),
        within_period=within,
    )
    f.check("period", "초일을 포함한 기본기간 안인가?", within, "66")


def _adjudication(f):
    form = f.choice("form", "judgment decision order", "판결·결정·명령 중 어느 형식인가?", "37")
    if form == "unknown":
        return
    judgment = form == "judgment"
    if judgment:
        f.flag("oral", "구두변론을 거쳤거나 법률상 예외가 있는가?", "37")
    else:
        f.notes.append("결정·명령은 구두변론을 생략할 수 있고 필요한 때에는 사실조사를 할 수 있다.")
    written = f.flag("written", "법관이 작성한 재판서가 있는가?", "38", judgment)
    if written:
        f.flag(
            "entries", "당사자 인적사항과 판결서의 검사·변호인 표시 등 기재 요건을 지켰는가?", "40"
        )
        f.flag("signed", "서명날인 또는 해당 재판서의 대체 방식이 적법한가?", "41")
    elif written is False and not judgment:
        f.flag("recorded", "고지할 때 조서에 재판을 기재했는가?", "38")
    if judgment or f.flag("appealable", "불복이 허용되는 결정·명령인가?", "39", False):
        f.flag("reasons", "이유를 명시했는가?", "39")
    f.flag("notice", "재판장의 선고·고지와 장소별 방식을 확인했는가?", "42")
    f.refs.append("43")
    if judgment:
        f.flag("read", "주문 낭독과 이유 요지 설명이 있었는가?", "43")
        _event(f, "pronounced", "판결 선고일은 언제인가?", "343")
        if f.flag("separate", "변론종결기일과 다른 선고기일을 지정했는가?", "318-4", False):
            f.flag("special", "따로 지정할 특별한 사정이 있는가?", "318-4")
            f.period("schedule", "변론종결 후 14일 내인가?", "318-4", days=14)
            if f.periods.get("schedule", {}).get("end") not in (None, f.findings.get("pronounced")):
                raise ValueError("conflicting pronouncement")
        result = f.choice(
            "result",
            "sentence acquittal procedural other",
            "형 선고·무죄·형식재판 등 어느 결과인가?",
            "39",
        )
        if result == "sentence":
            for k, p in (
                ("facts", "범죄될 사실"),
                ("evidence", "증거의 요지"),
                ("law", "법령의 적용"),
            ):
                f.flag(k, p + "을 판결이유에 명시했는가?", "323")
            if f.flag(
                "asserted", "범죄 성립 조각이나 형의 가중·감면 사유가 주장되었는가?", "323", False
            ):
                f.flag("answered", "해당 주장에 대한 판단을 명시했는가?", "323")
        elif result == "acquittal":
            f.refs.append("325")
            f.notes.append("형 선고 시의 제323조와 일반적인 이유 명시 의무를 구분한다.")
    if "execution" in f.data:
        f.period(
            "execution",
            "집행지휘가 필요한 재판의 선고·고지 후 10일 내 검사 송부인가?",
            "44",
            days=10,
        )
        if (
            judgment
            and f.findings.get("pronounced")
            and f.periods.get("execution", {}).get("start", f.findings["pronounced"])
            != f.findings["pronounced"]
        ):
            raise ValueError("execution starts on pronouncement")


def _correction(f):
    kind = f.choice(
        "kind",
        "clerical cassation",
        "재판서의 명백한 오기 또는 상고법원 판결 자체의 오류인가?",
        "procedure-rule-25",
    )
    if kind == "clerical":
        f.flag("obvious", "계산·기재 등 명백한 잘못인가?", "procedure-rule-25")
        f.flag("unchanged", "실질적 재판 내용을 바꾸지 않는가?", "procedure-rule-25")
        f.findings["form"] = "decision"
    elif kind == "cassation":
        f.refs.append("401")
        f.findings["form"] = "judgment"
        actor = f.choice(
            "actor",
            "court prosecutor appellant counsel other",
            "직권 또는 검사·상고인·변호인의 신청인가?",
            "400",
        )
        if actor == "other":
            f.risks.append("standing")
        elif actor not in ("court", "unknown"):
            f.flag("written", "이유를 적은 서면으로 신청했는가?", "400")
            f.period("request", "선고일부터 10일 내 신청인가?", "400", days=10)


def _costs(f):
    party = f.choice(
        "party",
        "accused complainant applicant withdrawer",
        "피고인·고소고발인·상소 또는 재심청구인·취하자 중 부담 대상은?",
        "186",
    )
    if party == "unknown":
        return
    if party == "accused":
        outcome = f.choice(
            "outcome",
            "sentence no_sentence prosecution_only",
            "형 선고·불선고 또는 검사만 상소·재심청구 후 기각·취하된 비용인가?",
            "186",
        )
        if outcome == "prosecution_only":
            f.refs.append("189")
            f.findings["burden"] = "barred"
        elif outcome == "sentence":
            unable = f.flag("unable", "경제적 사정으로 납부할 수 없는가?", "186", False)
            if unable is not None:
                f.findings["burden"] = "hardship_exception" if unable else "all_or_part"
        elif outcome == "no_sentence":
            attributable = f.flag(
                "attributable", "피고인에게 책임지울 사유로 발생한 비용인가?", "186"
            )
            if attributable:
                f.findings["burden"] = "discretionary"
        if "joint" in f.data:
            if f.flag("joint", "공범 비용의 연대부담을 검토하는가?", "187", False):
                f.notes.append("공범 비용의 연대부담은 재량이며 개별 부담 제한을 먼저 확인한다.")
    elif party == "complainant":
        requirements = [
            f.flag("initiated", "해당 고소·고발에 의해 공소가 제기되었는가?", "188"),
            f.flag("result", "피고인에게 무죄 또는 면소판결이 있었는가?", "188"),
            f.flag("fault", "고소·고발인에게 고의 또는 중과실이 있는가?", "188"),
        ]
        if all(requirements):
            f.findings["burden"] = "discretionary"
    elif party == "applicant":
        if f.flag(
            "failed", "검사와 피고인이 아닌 신청인의 상소·재심청구가 기각·취하되었는가?", "190"
        ):
            f.findings["burden"] = "discretionary"
    elif f.flag(
        "withdrawn", "피고인이 제기한 상소·재심청구를 피고인 아닌 사람이 취하했는가?", "190"
    ):
        f.findings["burden"] = "discretionary"
    if f.flag("imposed", "실제로 부담 재판이 있었는가?", "191", False):
        if f.findings.get("burden") == "hardship_exception":
            f.hold = "hardship_review"
        if f.findings.get("burden") == "barred":
            f.risks.append("prosecution_only")
        end = f.choice("termination", "judicial other", "재판으로 절차가 종료되었는가?", "193")
        if end != "unknown":
            if end == "judicial" and party == "accused":
                f.findings["remedy"] = "with_merits"
                f.flag("ex_officio", "피고인의 비용부담을 직권으로 재판했는가?", "191")
                if "merits" in f.data:
                    f.flag("merits", "본안재판에도 불복했는가?", "191")
            else:
                f.findings["remedy"] = "immediate"
                f.flag(
                    "ex_officio",
                    "절차종료 시 직권 결정했는가?",
                    "192" if end == "judicial" else "193",
                )
                if end == "other":
                    f.flag("last_court", "최종 계속 법원인가?", "193")
        if f.flag("amount", "부담 재판에 금액을 표시했는가?", "194", False) is False:
            f.findings["calculator"] = "executing_prosecutor"


def _compensation(f):
    if f.flag("final", "무죄판결이 확정되었는가?", "194-2") is not True:
        return
    f.flag("panel", "피고인이었던 자가 무죄판결 법원의 합의부에 청구했는가?", "194-3")
    final = _event(f, "final_date", "무죄 확정일은 언제인가?", "194-3")
    known = _event(f, "known_date", "무죄 확정을 안 날은 언제인가?", "194-3")
    filed = _event(f, "filed", "비용보상 청구일은 언제인가?", "194-3")
    dates = [d for d in (final, known, filed) if d]
    if dates != sorted(dates):
        raise ValueError("invalid compensation chronology")
    holidays = f.data.pop("holidays", None)
    if holidays is not None and (not isinstance(holidays, list) or not (final or known)):
        raise ValueError("invalid compensation holidays")
    for key, start, years in [("knowledge", known, 3), ("finality", final, 5)]:
        if start:
            raw = dict(
                start=start.isoformat(), end=filed.isoformat() if filed else None, holidays=holidays
            )
            f.period(
                key, f"{years}년 기한 안에 청구했는가?", "194-3", months=years * 12, derived=raw
            )
    exception = f.data.pop("exceptions", None)
    if exception is not None and (
        not isinstance(exception, list)
        or any(v not in ("fabrication", "partial", "capacity", "attributable") for v in exception)
    ):
        raise ValueError("invalid compensation exceptions")
    f.check(
        "exceptions",
        "허위 자백 등 법정 감액·제외 사유를 확인했는가?",
        True if exception is not None else None,
        "194-2",
    )
    if exception:
        f.findings["exceptions"] = sorted(set(exception))
        f.hold = "reduction_review"
    f.flag(
        "scope",
        "준비·공판기일 출석 여비·일당·숙박료와 변호인 보수 및 복수 변호인 제한을 확인했는가?",
        "194-4",
    )
    f.notes.append(
        "구금 등에 대한 형사보상과 구별한다. 두 청구기간을 모두 확인하고 실제 금액은 별도 산정한다."
    )
    if f.flag("decided", "보상 결정에 대한 불복 단계인가?", "194-3", False):
        f.findings["remedy"] = "immediate"


STAGES = {
    "act": _act,
    "documents": _documents,
    "access": _access,
    "minutes": _minutes,
    "service": _service,
    "duration": _duration,
    "adjudication": _adjudication,
    "correction": _correction,
    "costs": _costs,
    "compensation": _compensation,
}


def _share(obj, key, value, path, links):
    if value is None:
        return
    if not isinstance(obj, dict):
        raise ValueError("expected object for " + path)
    prior = obj.get(key)
    if prior is not None and (type(prior) != type(value) or prior != value):
        raise ValueError("conflicting " + path)
    obj[key] = value
    links.append(path)


def _start(stage, key, day, source, links):
    if not isinstance(stage, dict):
        raise ValueError(source)
    _share(stage.setdefault(key, {}), "start", day, source, links)


def _connect(results, appeal, special, links):
    if not isinstance(appeal, dict) or not isinstance(special, dict):
        raise ValueError("expected appeal and special objects")
    service = results["service"].findings if "service" in results else {}
    day = service.get("verified_date")
    doc = service.get("document")
    if (
        service.get("method") == "public"
        and "recovery" in appeal
        and doc in ("summary", "judgment_copy", "summons")
    ):
        _share(
            appeal["recovery"],
            "public_notice",
            True,
            "service -> appeal_recovery.public_notice",
            links,
        )
    if doc == "summary":
        if "immediate" in special:
            raise ValueError("summary notice and immediate trial are separate")
        target = None
        if "formal" in special:
            formal = special["formal"]
            if (
                not isinstance(formal, dict)
                or formal.get("source") == "immediate"
                or "immediate" in special
            ):
                raise ValueError("summary notice requires summary proceedings")
            if formal.get("source") in (None, "unknown"):
                formal["source"] = "summary"
            if formal.get("state") in ("filed", "accepted", "judgment") and formal.get("actor") in (
                "accused",
                "prosecutor",
            ):
                if (service.get("method") == "prosecutor") != (
                    formal["actor"] == "prosecutor"
                ) and day:
                    raise ValueError("check summary recipient")
                target = formal
        elif appeal.get("kind") == "formal" and "filing" in appeal:
            target = appeal["filing"]
        if target is not None and day:
            _start(target, "period", day, "service -> formal.period.start", links)
            _share(target, "trigger_verified", True, "service -> formal.trigger_verified", links)
        if (
            target is not None
            and not day
            and isinstance(target, dict)
            and target.get("trigger_verified") is True
        ):
            raise ValueError("unverified summary service")
    if day and doc == "record_notice" and "brief" in appeal:
        _start(appeal["brief"], "reasons", day, "service -> appeal_brief.reasons.start", links)
    decision = results["adjudication"].findings if "adjudication" in results else {}
    pronounced = decision.get("pronounced")
    if pronounced and doc == "judgment_copy" and day and day < pronounced:
        raise ValueError("judgment copy predates pronouncement")
    if pronounced and appeal.get("kind") in ("appeal", "cassation") and "filing" in appeal:
        _start(
            appeal["filing"],
            "period",
            pronounced,
            "adjudication -> appeal_filing.period.start",
            links,
        )
        _share(
            appeal["filing"],
            "trigger_verified",
            True,
            "adjudication -> appeal_filing.trigger_verified",
            links,
        )
    if (
        "compensation" in results
        and decision.get("result") in ("sentence", "procedural")
        and "partial" not in results["compensation"].findings.get("exceptions", [])
    ):
        raise ValueError("separate compensation from other judgments")
    for name in ("costs", "compensation"):
        if name not in results:
            continue
        facts = results[name].findings
        if (
            name == "costs"
            and facts.get("party") == "accused"
            and decision.get("result") in ("acquittal", "procedural")
            and facts.get("outcome") == "sentence"
        ):
            raise ValueError("inconsistent sentence")
        remedy = facts.get("remedy")
        if appeal and remedy:
            if remedy == "immediate" and appeal.get("kind") == "immediate":
                _share(
                    appeal.setdefault("challenge", {}),
                    "express",
                    True,
                    name + " -> appeal_challenge.express",
                    links,
                )
            elif remedy == "with_merits" and appeal.get("kind") in ("appeal", "cassation"):
                links.append("costs -> appeal.merits")
            else:
                raise ValueError("check cost remedy")


def link_detention(steps, detention, links):
    if "duration" not in steps or not isinstance(detention, dict):
        return detention
    duration = steps["duration"]
    if (
        duration.findings.get("kind") != "warrant"
        or duration.route == "transition_review"
        or "elapsed_seconds" not in duration.findings
    ):
        return detention
    result = detention.copy()
    for key in ("elapsed_seconds", "excluded_seconds"):
        _share(result, key, duration.findings[key], "duration -> detention." + key, links)
    return result


def review(raw, as_of, prosecution, trial, appeal, special, links):
    if (
        not isinstance(raw, dict)
        or not raw
        or any(k not in STAGES or not isinstance(v, dict) for k, v in raw.items())
    ):
        raise ValueError("provide named procedure stage objects")
    if not as_of or not EFFECTIVE <= as_of <= CHECKED:
        return (
            {
                k: Process(as_of, k, "date_review", (), (), ("기준일 검토 필요",), (), {}, {})
                for k in raw
            },
            appeal,
            special,
        )
    for data, keys in ((prosecution, ("charge",)), (trial, ("hearing", "witness"))):
        if not isinstance(data, dict) or any(not isinstance(data.get(k, {}), dict) for k in keys):
            raise ValueError("invalid linked procedure")
    if "costs" in raw and "compensation" in raw:
        raise ValueError("separate cost burden and reimbursement")
    results = {}
    for name, fn in STAGES.items():
        if name not in raw:
            continue
        f = _Facts(name, raw[name], as_of)
        if name == "act":
            kind = f.data.get("kind")
            if kind == "copy":
                _share(
                    f.data,
                    "served",
                    prosecution.get("charge", {}).get("served"),
                    "charge.served -> act.served",
                    links,
                )
                _share(
                    f.data,
                    "served",
                    trial.get("hearing", {}).get("copy"),
                    "hearing.copy -> act.served",
                    links,
                )
            if kind == "witness":
                _share(
                    f.data,
                    "notice",
                    trial.get("witness", {}).get("notice"),
                    "witness.notice -> act.notice",
                    links,
                )
        try:
            fn(f)
        except OverflowError as error:
            raise ValueError("unsupported date range") from error
        results[name] = f.finish(Process)
        if name == "service" and results[name].route == "criteria_review":
            f.findings["verified_date"] = f.findings["effective"]
    appeal, special = deepcopy(appeal), deepcopy(special)
    _connect(
        results, appeal if appeal is not None else {}, special if special is not None else {}, links
    )
    return results, appeal, special
