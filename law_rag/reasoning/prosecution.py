"""Review a single accused, offense and procedural history. Never decide guilt or admissibility."""

from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta

from .custody import _article
from .evidence_review import EFFECTIVE, Check, EvidenceScreen
from .legal_schema import FactStatus

CHECKED = "2026-12-24"
APPEAL, OBJECT = "prosecution-57", "investigation-rule-53-2"
ATTACH, MODIFY = "procedure-rule-118", "procedure-rule-142"
PARTIES, LATE = "93도1689", "2005도8976"
PREJUDICE, IDENTITY, DEFENSE = "2009도7436", "2004도6390", "2006도1667"
ARTICLES = """66 223 224 225 226 227 228 230 231 232 233 234 235 236 237 238 239
245-5 245-6 245-7 245-8 246 247 248 254 255 257 258 259 260 261 262 262-2 262-3 262-4 264 266 298 327 328 329""".split()


@dataclass(frozen=True)
class Procedure(EvidenceScreen):
    risks: tuple[str, ...]
    findings: dict
    periods: dict
    knowledge_id = "kr.criminal.prosecution"
    title = "소추조건과 공소절차 검토"
    statutes = {k: _article(k) for k in ARTICLES}
    statutes.update(
        {
            APPEAL: (
                "공소청법 제57조",
                "https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1035298851",
            ),
            OBJECT: (
                "수사준칙 제53조의2",
                "https://www.law.go.kr/LSW/lsInfoP.do?efYd=20261002&lsiSeq=290263",
            ),
            ATTACH: ("형사소송규칙 제118조", "https://www.law.go.kr/법령/형사소송규칙/제118조"),
            MODIFY: ("형사소송규칙 제142조", "https://www.law.go.kr/법령/형사소송규칙/제142조"),
        }
    )
    precedents = {
        PARTIES: "반의사불벌죄와 공범 간 고소불가분의 구별",
        LATE: "공소제기 뒤 고소 추완 문제",
        PREJUDICE: "예단 가능성과 공소장 기재에 대한 이의 시점",
        IDENTITY: "기본적 사실관계 및 규범적 요소",
        DEFENSE: "공소장변경 없는 사실 인정과 실질적 방어권",
    }


def _date(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError("expected YYYY-MM-DD")
    return date.fromisoformat(value)


def _calendar_end(start, months):
    # Count from the next day, using calendar months rather than 30-day blocks.
    first = start + timedelta(days=1)
    y, m = divmod(first.month - 1 + months, 12)
    y += first.year
    m += 1
    last = monthrange(y, m)[1]
    if first.day > last:
        return date(y, m, last)
    return date(y, m, first.day) - timedelta(days=1)


class _Facts:
    """Consume just the fields meaningful on the chosen path, rejecting stray facts."""

    def __init__(self, name, raw, as_of):
        if not isinstance(raw, dict):
            raise ValueError(name + " must be an object")
        self.name = name
        self.data = raw.copy()
        self.when = _date(as_of)
        self.checks = []
        self.risks = []
        self.refs = []
        self.notes = []
        self.findings = {}
        self.periods = {}
        self.hold = None
        self.transition = False

    def choice(self, key, options, prompt, basis):
        value = self.data.pop(key, "unknown")
        if not isinstance(value, str) or value not in options.split() + ["unknown"]:
            raise ValueError(self.name + "." + key)
        self.check(key, prompt, None if value == "unknown" else True, basis)
        self.findings[key] = value
        return value

    def read(self, key):
        v = self.data.pop(key, None)
        if v is not None and type(v) is not bool:
            raise ValueError(self.name + "." + key + " must be boolean or null")
        return v

    def check(self, key, prompt, value, basis, required=True):
        status = (
            FactStatus.MISSING
            if value is None
            else FactStatus.SATISFIED if value else FactStatus.UNSATISFIED
        )
        self.checks.append(Check(key, prompt, status, basis))
        self.refs.append(basis)
        if required and value is False:
            self.risks.append(key)
        return value

    def flag(self, key, prompt, basis, required=True):
        return self.check(key, prompt, self.read(key), basis, required)

    def period(self, key, prompt, basis, *, months=0, days=0, record_only=False, derived=None):
        raw = self.data.pop(key, None) if derived is None else derived
        self.refs.append("66")
        valid = None
        if raw is not None:
            if not isinstance(raw, dict) or set(raw) - {"start", "end", "holidays"}:
                raise ValueError("invalid period " + key)
            start = _date(raw.get("start"))
            end = _date(raw["end"]) if raw.get("end") is not None else None
            if start > self.when or end and not start <= end <= self.when:
                raise ValueError("invalid chronology " + key)
            holidays = raw.get("holidays")
            if holidays is not None and not isinstance(holidays, list):
                raise ValueError("holidays must be an array")
            closed = {_date(d) for d in holidays or []}
            nominal = _calendar_end(start, months) if months else start + timedelta(days=days)
            due = nominal
            while due.weekday() >= 5 or due in closed:
                due += timedelta(days=1)
            if end:
                if end <= due:
                    valid = True
                elif holidays is not None:
                    valid = False
            self.periods[key] = dict(
                start=start.isoformat(),
                end=end.isoformat() if end else None,
                nominal=nominal.isoformat(),
                weekend_adjusted=due.isoformat(),
                holidays_checked=holidays is not None,
                within_period=valid,
            )
            if start < _date(EFFECTIVE):
                self.transition = True
                self.notes.append(
                    "시행일 전부터 진행된 기간은 부칙 및 구법 적용 여부를 별도 확인한다."
                )
            if end and end > due and holidays is None:
                self.notes.append(key + "의 말일 공휴일 자료를 확인한다.")
        if not record_only:
            self.check(key, prompt, valid, basis)
        return valid

    def finish(self, screen=Procedure):
        if self.data:
            raise ValueError(f"{self.name}: unknown or inapplicable fields {sorted(self.data)}")
        missing = any(c.status == FactStatus.MISSING for c in self.checks)
        route = (
            "transition_review"
            if self.transition
            else self.hold
            or ("procedure_risk" if self.risks else "needs_facts" if missing else "criteria_review")
        )
        return screen(
            self.when.isoformat(),
            self.name,
            route,
            tuple(self.checks),
            tuple(dict.fromkeys(self.refs)),
            tuple(dict.fromkeys(self.notes)),
            tuple(self.risks),
            self.findings,
            self.periods,
        )


def _complaint(f):
    offense = f.choice(
        "offense",
        "complaint_required against_will ordinary",
        "친고죄·반의사불벌죄·일반 범죄 중 어디에 해당하는가?",
        "232",
    )
    kind = f.choice(
        "kind",
        "complaint accusation none",
        "고소·고발 여부와 처벌 요구의 실질을 확인했는가?",
        "237",
    )
    if kind in {"complaint", "accusation"}:
        f.flag("form", "사법경찰관에 대한 서면·구술 방식과 구술 시 서류 작성을 확인했는가?", "237")
        f.flag(
            "relationship_ok",
            "직계존속 제한과 특별법 예외를 확인했는가?",
            "224" if kind == "complaint" else "235",
        )
    if kind == "complaint":
        role = f.choice(
            "holder",
            "victim representative bereaved relative deceased_defamation designated other",
            "실제 고소권자는 누구인가?",
            "223",
        )
        if role == "representative":
            f.flag("qualified", "독립하여 고소할 피해자의 법정대리인인가?", "225")
        elif role == "bereaved":
            f.flag(
                "qualified",
                "피해자가 사망했고 배우자·직계친족·형제자매가 피해자의 명시적 의사에 반하지 않게 고소했는가?",
                "225",
            )
        elif role == "relative":
            f.flag("qualified", "법정대리인 또는 그 친족이 피의자인 경우 피해자의 친족인가?", "226")
        elif role == "deceased_defamation":
            f.flag("qualified", "사자명예훼손에서 사자의 친족 또는 자손인가?", "227")
        elif role == "designated":
            f.flag(
                "qualified", "고소권자 부재 시 이해관계인의 신청과 검사 지정을 확인했는가?", "228"
            )
        elif role == "other":
            f.hold = "standing_review"
        f.flag("intent", "범죄사실과 처벌을 구하는 의사 및 고소능력을 확인했는가?", "223")
        if f.flag("proxy", "대리인에 의한 고소인가?", "236", False):
            f.flag("authorized", "유효한 대리권이 있는가?", "236")
        if f.flag("refiled", "같은 고소권자가 취소 후 다시 고소했는가?", "232", False):
            f.risks.append("refiled")
    elif kind == "accusation":
        f.flag("report", "범죄를 신고해 처벌을 구하는 고발인가?", "234")
    if kind == "accusation" and f.flag(
        "exclusive", "특별법상 고발이 있어야 기소할 수 있는 사건인가?", "234", False
    ):
        f.hold = "special_rule_review"
    if kind in {"complaint", "accusation"} and offense in {"ordinary", "against_will"}:
        if "withdrawn" in f.data and f.flag(
            "withdrawn", "고소·고발 자체가 취소되었는가?", "239", False
        ):
            f.flag("withdrawal_form", "취소의 상대방과 서면·구술 방식 및 기록을 확인했는가?", "239")
            f.notes.append("고소·고발 취소와 피해자의 처벌불원 의사표시를 구분한다.")
    if offense == "complaint_required":
        f.refs.extend(["231", "233", "327", LATE])
        if kind in {"none", "accusation"}:
            f.risks.append("complaint_absent")
            f.findings["condition"] = "complaint_missing"
        elif kind == "complaint":
            ordinary = f.flag(
                "ordinary_limit", "특별법상 특례 없이 일반 고소기간이 적용되는가?", "230", False
            )
            if ordinary:
                f.period(
                    "filing",
                    "각 고소권자가 범인을 안 날 또는 불가항력이 사라진 날부터 6개월 이내인가?",
                    "230",
                    months=6,
                )
            elif ordinary is False:
                f.hold = "special_rule_review"
            f.flag(
                "before_charge", "공소제기 전 고소였는가? 미기소라면 그 사실을 확인했는가?", LATE
            )
            if f.flag("joint", "공범에 대한 효력 확장이 문제되는가?", "233", False):
                if f.flag(
                    "same_condition",
                    "동일 친고죄의 공범이며 신분 등으로 소추조건이 달라지지 않는가?",
                    "233",
                    False,
                ):
                    f.findings["joint_effect"] = "complaint_and_withdrawal_review"
                else:
                    f.hold = "joint_review"
            if f.flag("withdrawn", "고소를 취소했는가?", "232", False):
                f.refs.append("239")
                _withdrawal(f)
    elif offense == "against_will":
        f.refs.extend([PARTIES, "327"])
        f.findings["joint_effect"] = "individual_review"
        if f.flag(
            "opposition",
            "이 피고인에 대해 피해자가 명시적으로 처벌을 원하지 않거나 처벌희망을 철회했는가?",
            "232",
            False,
        ):
            _withdrawal(f)
    elif offense == "ordinary":
        f.notes.append("일반 범죄의 고소·고발 취소를 곧바로 공소기각 사유로 처리하지 않는다.")


def _withdrawal(f):
    timely = f.flag("before_judgment", "제1심 판결 선고 전이었는가?", "232", False)
    if timely:
        f.flag(
            "effective_expression", "본인의 의사와 상대방·표시 방식 등 효력을 확인했는가?", "232"
        )
        f.findings["condition"] = "withdrawal_review"
        f.hold = "withdrawal_review"
        f.notes.append("기소 전이면 소추조건, 기소 후이면 공소기각 판결 사유를 검토한다.")
    elif timely is False:
        f.findings["condition"] = "late_expression"
        f.notes.append("선고 후의 취소·철회에 제1심 선고 전과 같은 효력을 부여하지 않는다.")


def _police(f):
    result = f.choice(
        "decision",
        "referred nonreferral",
        "혐의 인정에 따른 송치인지 불송치인지 확인했는가?",
        "245-5",
    )
    if f.flag("on_report", "고소·고발에 따라 수사한 사건인가?", "238", False):
        f.period(
            "decision_time",
            "수리일부터 3개월 이내에 수사를 완료하고 송치 여부를 결정했는가?",
            "238",
            months=3,
        )
    f.flag(
        "materials",
        "지체 없이 수사기록·증거물과 목록을 보내고 불송치 시 서면 이유도 붙였는가?",
        "245-5",
    )
    if result == "referred":
        f.flag("sent", "혐의가 인정되어 사건을 지체 없이 검사에게 송치했는가?", "245-5")
    elif result == "nonreferral":
        f.period("notice", "서류 등 송부일부터 7일 안에 서면 통지했는가?", "245-6", days=7)
        f.flag("packet", "불송치 취지·이유, 결정서와 이의신청 안내 및 서식을 보냈는가?", "245-6")
        f.notes.append(
            "관계 서류·증거물의 송부와 사건 송치를 구분하고 검사의 90일 내 반환을 확인한다."
        )
        if f.flag("objected", "이의신청이 있었는가?", "245-7", False):
            who = f.choice(
                "objector",
                "complainant accuser other",
                "통지를 받은 이의신청인의 지위를 확인했는가?",
                "245-7",
            )
            f.flag(
                "recipient", "법정 통지 대상자가 통지를 받고 소속 관서장에게 신청했는가?", "245-7"
            )
            if who == "accuser":
                f.flag(
                    "decree_eligible",
                    "수사준칙이 정한 범죄 및 고발인과의 관계 요건을 충족하는가?",
                    OBJECT,
                )
            objection = f.data.get("objection")
            normal = f.period(
                "objection", "통지받은 날부터 3개월 이내인가?", "245-7", months=3, record_only=True
            )
            if normal is False:
                f.check("objection", "통지일부터 일반 3개월 이내인가?", False, "245-7", False)
                if f.flag(
                    "extended",
                    "정당한 사유로 관서장이 실제로 연장했고 허가된 기간 안에 신청했는가?",
                    "245-7",
                ):
                    if not f.periods.get("notice"):
                        raise ValueError("extension requires dispatch date in notice")
                    outer = dict(objection, start=f.periods["notice"]["start"])
                    f.period(
                        "outer_limit",
                        "송부일부터 6개월 범위 안인가?",
                        "245-7",
                        months=6,
                        derived=outer,
                    )
            else:
                f.check("objection", "통지받은 날부터 3개월 이내인지 확인했는가?", normal, "245-7")
            f.flag(
                "handled",
                "적법한 신청 후 지체 없는 송치·송부와 결과·이유 통지를 확인했는가?",
                "245-7",
            )
        if f.flag("reinvestigation", "검사가 재수사를 요구했는가?", "245-8", False):
            f.flag(
                "written_request",
                "위법·부당 사유의 구체적 서면 명시, 서류 반환 및 통지를 확인했는가?",
                "245-8",
            )
            f.flag(
                "request_time",
                "최초 요구 3개월과 예외, 재요구 1개월의 기산점·시한을 확인했는가?",
                "245-8",
            )
            f.flag(
                "completed",
                "경찰의 3개월 또는 지정 기한 내 재수사 및 결과 통보·송치 여부를 확인했는가?",
                "245-8",
            )


def _disposition(f):
    decision = f.choice(
        "decision", "indicted nonprosecution", "검사의 기소·불기소 처분을 확인했는가?", "246"
    )
    if f.flag("on_report", "고소·고발에 의해 수사한 사건인가?", "257", False):
        f.period(
            "decision_time", "송치·송부일부터 3개월 안에 기소 여부를 결정했는가?", "257", months=3
        )
        f.period("notice", "처분일부터 7일 내 고소·고발인에게 서면으로 통지했는가?", "258", days=7)
        if decision == "nonprosecution" and f.flag(
            "reasons_requested", "불기소 이유 설명을 청구했는가?", "259", False
        ):
            f.period("reasons", "청구일부터 7일 이내에 서면으로 이유를 설명했는가?", "259", days=7)
    if decision == "nonprosecution":
        f.flag("suspect_notice", "피의자에게 즉시 통지했는가?", "258")
        if f.flag("appealed", "불기소처분에 항고하였는가?", APPEAL, False):
            f.flag(
                "appeal_form",
                "항고권자 및 지방공소청·지청을 거친 서면 항고 절차를 확인했는가?",
                APPEAL,
            )
            f.period(
                "appeal",
                "통지일 또는 책임 없는 사유가 소명된 경우 그 해소일부터 30일 이내인가?",
                APPEAL,
                days=30,
            )


def _petition(f):
    party = f.choice(
        "applicant",
        "complainant accuser other",
        "고소권자로서 고소했는지, 고발인인지 확인했는가?",
        "260",
    )
    if party == "complainant":
        f.flag("entitled", "실제 고소권자로서 고소한 사람인가?", "260")
    if party == "accuser":
        crime = f.choice(
            "crime", "123 124 125 126 other", "형법 제123조부터 제126조까지의 고발사건인가?", "260"
        )
        if crime == "126":
            f.flag("will_respected", "피공표자가 명시한 의사에 반하지 않는가?", "260")
        elif crime == "other":
            f.hold = "special_standing_review"
    elif party == "other":
        f.hold = "standing_review"
    f.flag("notice_received", "검사로부터 불기소 통지를 받았는가?", "260")
    route = f.choice(
        "path",
        "rejected reopened inactive expiry no_appeal",
        "항고기각 또는 항고전치 예외의 근거는 무엇인가?",
        "260",
    )
    if route == "no_appeal":
        f.risks.append("appeal_missing")
    elif route == "expiry":
        f.flag("imminent", "공소시효 만료일 30일 전까지 기소하지 않았는가?", "260")
        f.flag("filed_in_time", "공소시효 만료일 전날까지 제출했는가?", "260")
    elif route != "unknown":
        if route == "reopened":
            f.flag("renewed", "항고 후 재기된 사건에서 다시 불기소 통지를 받았는가?", "260")
        if route == "inactive":
            f.flag("three_months", "항고 신청 후 처분 없이 3개월이 경과했는가?", "260")
        f.period(
            "filing",
            "항고기각 통지일 또는 예외사유 발생일부터 10일 이내 제출했는가?",
            "260",
            days=10,
        )
    f.flag(
        "filed_properly",
        "관할 고등법원 및 지방공소청장·지청장에 대한 제출과 범죄사실·증거 기재를 확인했는가?",
        "260",
    )
    f.refs.extend(["261", "262-4"])
    result = f.choice(
        "result",
        "pending withdrawn dismissed granted",
        "재정신청 진행 상태와 결정 종류는 무엇인가?",
        "262",
    )
    if result == "pending" and not f.hold:
        f.hold = "pending_decision"
    if result == "withdrawn":
        f.flag("before_decision", "결정 전 취소이며 같은 사람이 재신청하지 않았는가?", "264")
        f.notes.append("취소의 효과는 다른 공동신청권자에게 미치지 않는다.")
    elif result in {"dismissed", "granted"}:
        f.period(
            "court_notice",
            "법원이 신청서를 송부받은 날부터 10일 내 피의자에게 통지했는가?",
            "262",
            days=10,
        )
        f.period(
            "court_decision",
            "법원이 신청서를 송부받은 날부터 3개월 내 결정했는가?",
            "262",
            months=3,
        )
        f.flag("hearing", "비공개 심리 원칙과 특별사정, 기록 열람 제한을 확인했는가?", "262-2")
        if result == "dismissed":
            f.notes.append(
                "기각결정에는 즉시항고를 검토한다. 확정 후 다른 중요한 증거 발견이 없는 소추는 제한된다."
            )
            if f.flag("charged_after_final", "기각 확정 후 소추했는가?", "262", False):
                f.flag("new_evidence", "다른 중요한 증거를 발견했는가?", "262")
        else:
            f.flag(
                "followed", "불복 제한과 담당 검사 지정 및 실제 공소제기 절차를 확인했는가?", "262"
            )
            f.findings["limitation"] = "decision_date_for_limitation_only"
            f.notes.append(
                "공소시효에 한해 결정일에 기소한 것으로 본다. 실제 공소장 제출은 별도다."
            )


def _charge(f):
    f.refs.append("327")
    f.flag("prosecutor", "검사가 관할 법원에 공소장을 제출했는가?", "246")
    f.flag("contents", "피고인 특정, 죄명, 공소사실, 적용법조와 부본을 확인했는가?", "254")
    f.flag("specific", "시일·장소·방법 등으로 다른 사실과 구분되고 방어가 가능한가?", "254")
    f.flag("scope", "지정 피고인과 범죄사실의 단일성·일부 기소 범위를 확인했는가?", "248")
    f.flag(
        "served",
        "피고인 또는 변호인에게 지체 없이, 첫 공판기일 전 5일까지 부본을 송달했는가?",
        "266",
    )
    if "alternatives" in f.data:
        f.flag("alternatives", "예비적·택일적 기재의 범위와 각 사실을 특정했는가?", "254")
    if "duplicate" in f.data and f.flag(
        "duplicate", "동일 피고인에 대해 이미 기소된 같은 사건을 다시 기소했는가?", "327", False
    ):
        f.risks.append("duplicate")
    if f.flag(
        "prejudice",
        "필수 첨부 외의 인용·첨부나 불필요한 기재가 법원에 예단을 줄 우려가 있는가?",
        ATTACH,
        False,
    ):
        f.refs.extend([PREJUDICE, "327"])
        timely = f.flag("objected", "피고인 측에서 적시에 이의했는가?", PREJUDICE, False)
        if timely is False and f.flag(
            "advanced",
            "법원이 실체 파악에 지장 없이 증거조사를 끝내 심증 형성에 이르렀는가?",
            PREJUDICE,
            False,
        ):
            f.findings["prejudice"] = "late_objection_review"
            f.hold = "late_objection_review"
        else:
            f.hold = "prejudice_review"
    if f.flag("withdrawn", "검사가 공소를 취소했는가?", "255", False):
        f.flag(
            "withdrawal_valid",
            "제1심 선고 전 취소 및 이유 기재 서면 또는 공판정 구술 요건을 확인했는가?",
            "255",
        )
        f.refs.append("328")
        f.findings["withdrawal"] = "dismissal_order_review"
        if f.flag("refiled", "취소로 인한 공소기각 결정 확정 후 다시 기소했는가?", "329", False):
            f.flag(
                "new_evidence", "취소 후 해당 범죄사실에 관해 다른 중요한 증거를 발견했는가?", "329"
            )
            f.refs.append("327")
        else:
            f.hold = "withdrawal_review"


def _amendment(f):
    f.refs.extend(["298", IDENTITY, DEFENSE])
    same = f.flag(
        "identity",
        "행위와 기본적 사회적 사실관계 및 규범적 요소를 종합할 때 동일성이 유지되는가?",
        IDENTITY,
    )
    mode = f.choice(
        "mode",
        "written oral unchanged",
        "서면·구술 변경 또는 변경 없는 사실 인정 중 어느 경우인가?",
        "298",
    )
    if same is False:
        f.findings["scope"] = "outside_identity"
        f.hold = "identity_review"
    if mode == "unchanged":
        f.flag(
            "within_charge",
            "변경 없이 인정할 사실이 기소사실에 포함되거나 허용되는 범위인가?",
            DEFENSE,
        )
        f.flag("defense_preserved", "피고인의 방어권 행사에 실질적인 불이익이 없는가?", DEFENSE)
        return
    if mode == "oral":
        f.flag("present", "피고인이 재정한 공판정인가?", MODIFY)
        benefit, consent = f.read("beneficial"), f.read("consented")
        f.check(
            "oral_basis",
            "피고인에게 이익이 되거나 피고인이 동의했는가?",
            True if True in (benefit, consent) else None if None in (benefit, consent) else False,
            MODIFY,
        )
    elif mode == "written":
        f.flag("copies", "변경허가신청서의 제출과 부본 송달을 확인했는가?", MODIFY)
    if mode in {"oral", "written"}:
        permitted = f.flag("permitted", "법원 허가를 받아 변경했는가?", "298", False)
        if permitted is False and same is not False:
            f.hold = "permission_review"
        if same is False and permitted:
            f.risks.append("permission_conflict")
        if permitted:
            f.flag("notified", "변경 사유를 피고인 또는 변호인에게 신속히 알렸는가?", "298")
            if f.flag("disadvantage", "피고인의 불이익이 증가할 염려가 있는가?", "298", False):
                f.flag(
                    "preparation",
                    "필요한 방어 준비 기회와 공판절차 정지 필요성을 검토했는가?",
                    "298",
                )


STAGES = {
    "complaint": _complaint,
    "police": _police,
    "disposition": _disposition,
    "petition": _petition,
    "charge": _charge,
    "amendment": _amendment,
}


def _share(dest, key, value, link, links):
    if dest.get(key) not in (None, "unknown", value):
        raise ValueError("conflicting facts: " + link)
    dest[key] = value
    links.append(link)


def _timeline(screens):
    """Compare dates of the same proceeding. Sending notice need not equal receipt."""

    def at(stage, period, field):
        if stage in screens:
            return screens[stage].periods.get(period, {}).get(field)

    def ordered(*dates):
        known = [v for v in dates if v is not None]
        if known != sorted(known):
            raise ValueError("inconsistent procedural chronology")

    def same(a, b):
        if a and b and a != b:
            raise ValueError("inconsistent dates for the same event")

    same(at("petition", "court_notice", "start"), at("petition", "court_decision", "start"))
    same(at("disposition", "decision_time", "end"), at("disposition", "notice", "start"))
    ordered(
        at("complaint", "filing", "end"),
        at("police", "decision_time", "start"),
        at("police", "decision_time", "end"),
        at("police", "notice", "start"),
        at("disposition", "decision_time", "start"),
        at("disposition", "decision_time", "end"),
        at("disposition", "notice", "start"),
    )
    ordered(
        at("police", "notice", "start"),
        at("police", "notice", "end"),
        at("police", "objection", "start"),
    )
    ordered(
        at("disposition", "decision_time", "end"),
        at("disposition", "notice", "start"),
        at("disposition", "reasons", "start"),
    )
    ordered(at("petition", "court_notice", "end"), at("petition", "court_decision", "end"))
    ordered(
        at("disposition", "decision_time", "end"),
        at("disposition", "notice", "start"),
        at("disposition", "notice", "end"),
        at("disposition", "appeal", "start"),
        at("disposition", "appeal", "end"),
        at("petition", "filing", "start"),
        at("petition", "filing", "end"),
        at("petition", "court_notice", "start"),
        at("petition", "court_decision", "start"),
    )


def review(raw, as_of, investigation=None):
    if (
        not isinstance(raw, dict)
        or not raw
        or set(raw) - STAGES.keys()
        or not all(isinstance(v, dict) for v in raw.values())
    ):
        raise ValueError("provide named prosecution stage objects")
    if as_of is not None:
        _date(as_of)
    if not as_of or not EFFECTIVE <= as_of <= CHECKED:
        return {
            name: Procedure(as_of, name, "date_review", (), (), ("기준일 검토 필요",), (), {}, {})
            for name in STAGES
            if name in raw
        }, []
    stages = {k: v.copy() for k, v in raw.items()}
    links = []
    opening = investigation.opening if investigation else None
    if opening and opening.source in {"complaint", "accusation"} and "complaint" in stages:
        _share(
            stages["complaint"],
            "kind",
            opening.source,
            "investigation.opening -> complaint.kind",
            links,
        )
        if opening.oral and opening.documented is False and stages["complaint"].get("form") is True:
            raise ValueError("oral report was not documented")
    kind = stages.get("complaint", {}).get("kind")
    if kind in ("complaint", "accusation"):
        for target in ("police", "disposition"):
            if target in stages:
                if (
                    stages[target].get("on_report") is not None
                    and stages[target]["on_report"] is not True
                ):
                    raise ValueError("conflicting complaint source")
                stages[target]["on_report"] = True
                links.append("complaint.kind -> " + target + ".on_report")
        party = "complainant" if kind == "complaint" else "accuser"
        if "petition" in stages:
            _share(
                stages["petition"],
                "applicant",
                party,
                "complaint.kind -> petition.applicant",
                links,
            )
        if stages.get("police", {}).get("objected") is True:
            _share(stages["police"], "objector", party, "complaint.kind -> police.objector", links)
    if kind == "none" and any(
        stages.get(k, {}).get("on_report") is True for k in ("police", "disposition")
    ):
        raise ValueError("conflicting report source")
    if kind == "none" and "petition" in stages:
        raise ValueError("petition applicant and complaint source disagree")
    disposition = stages.get("disposition", {})
    petition = stages.get("petition", {})
    if "police" in stages and "disposition" in stages:
        links.append("police -> disposition")
    if "petition" in stages and "disposition" in stages:
        if disposition.get("decision") != "nonprosecution":
            raise ValueError("petition requires an initial nonprosecution decision")
        if disposition.get("appealed") is False and petition.get("path") in {
            "rejected",
            "reopened",
            "inactive",
        }:
            raise ValueError("appeal path conflicts with disposition")
        if disposition.get("appealed") is True and petition.get("path") == "no_appeal":
            raise ValueError("inconsistent appeal history")
        links.append("disposition -> petition")
    if "charge" in stages or "amendment" in stages:
        if "petition" in stages:
            if petition.get("result") != "granted" and not (
                petition.get("result") == "dismissed"
                and petition.get("charged_after_final") is True
            ):
                raise ValueError("separate the later indictment from an unresolved petition")
            links.append("petition -> " + ("charge" if "charge" in stages else "amendment"))
        elif disposition.get("decision") == "nonprosecution":
            raise ValueError("separate the subsequent prosecution history")
        if "amendment" in stages and "charge" in stages:
            if stages["charge"].get("withdrawn") is True and not stages["charge"].get("refiled"):
                raise ValueError("cannot amend withdrawn charges")
            links.append("charge -> amendment")
    screens = {}
    for name, fn in STAGES.items():
        if name in stages:
            f = _Facts(name, stages[name], as_of)
            fn(f)
            screens[name] = f.finish()
    _timeline(screens)
    return screens, links
