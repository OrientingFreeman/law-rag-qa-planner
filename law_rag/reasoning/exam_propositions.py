"""Extract a claim separately from the rule used to test it. No answer or exam ID input."""

from __future__ import annotations

from dataclasses import dataclass
import re

from .exam_rules import arguments
from .exam_knowledge import VERSION, compare
from .exam_semantic import clauses, resolve, task
from .exam_match import match
from .exam_search import align, index
from .exam_structure import extract, infer
from .exam_entailment import ground
from .exam_case_rules import prove
from .exam_subsumption import case_passage, compose


# Keep circled numbers intact: they can refer to another proposition.
def compact(text):
    return re.sub(r"\s+", "", text).rstrip(".。").translate(str.maketrans("ㆍ․", "··"))


ACTOR = re.compile(
    r"사법경찰관|수사기관|재판장|법원|검사|피고인|피의자|변호인|법정대리인|고소권자|증인|배심원|피해자"
)
MODAL = {
    "할수있다": "허용",
    "할수없다": "불허",
    "할수는없다": "불허",
    "하지못한다": "불허",
    "하여야한다": "의무",
    "해야한다": "의무",
    "하여서는아니된다": "불허",
    "허용된다": "허용",
    "허용되지않는다": "불허",
    "허용되지아니한다": "불허",
    "가능하다": "허용",
    "불가능하다": "불허",
    "하지않아도된다": "의무없음",
    "인정된다": "인정",
    "인정되지않는다": "부정",
    "인정되지아니한다": "부정",
    "적용된다": "적용",
    "적용되지않는다": "배제",
    "적용되지아니한다": "배제",
    "필요하다": "필요",
    "필요하지않다": "불필요",
    "필요없다": "불필요",
}
END = re.compile("(" + "|".join(sorted(MODAL, key=len, reverse=True)) + ")$")
CIRCLED = "①②③④⑤"
QUANTITY = re.compile(r"(\d+)(시간|개월|주일|만원|년|일|회|인)(이내|이상|이하|미만|초과|전|후)?")
# Only the terminal assertion is used. Negative words inside conditions have no vote.
PERMIT = r"(?P<claim>할수있다|할수없다|할수는없다|하지못한다|하여서는아니된다)"
ALLOW = r"(?P<claim>허용된다|허용되지않는다|허용되지아니한다|가능하다|불가능하다)"
DUTY = r"(?P<claim>하여야한다|해야한다|하지않아도된다)"
APPLY = r"(?P<claim>적용된다|적용되지않는다|적용되지아니한다)"


@dataclass(frozen=True)
class ClaimRule:
    topic: str
    actor: str
    condition: str
    effect: str
    expected: str
    refs: str
    pattern: str
    since: int = 0

    def parse(self, s, year):
        m = re.fullmatch(self.pattern, s)
        if not m:
            return
        raw = m["claim"]
        claim = MODAL.get(raw, raw)
        if self.topic == "arrest_standing":
            claim = "한정" if raw == "만이" else "비한정"
        # Compare enumerations independent of ordering, without dropping an extra item.
        if self.topic == "summary_penalties":
            claim = "·".join(sorted(set(re.split(r"[,·]|또는|및", raw))))
        return dict(
            topic=self.topic,
            actor=self.actor,
            condition=self.condition,
            effect=self.effect,
            claim=claim,
            expected=self.expected,
            references=self.refs.split(),
            since=self.since or None,
            date_hold=bool(self.since and (not year or year < self.since)),
        )


# The regex encodes the linguistic frame, not a question number or a selected option.
# For modals, the polarity of the extracted conclusion is compared with the rule.
TESTS = (
    ClaimRule(
        "recusal",
        "변호인",
        "피고인의 명시적 의사에 반하지 않음",
        "기피 신청",
        "허용",
        "18",
        r"변호인은피고인의명시(?:적|한)의사에반하지(?:않는|아니하는)(?:한|때만|때에는)(?:법관에대한)?기피의?신청을?"
        + PERMIT,
    ),
    ClaimRule(
        "summary_recusal",
        "법원·법관",
        "지연 목적이 명백한 기피 신청",
        "처리 형식",
        "기각",
        "20",
        r"(?:기피신청이)?소송의지연을목적으로함이명백한(?:때|경우)에는기피신청을받은법원또는법관은결정으로이를(?P<claim>기각|인용|각하)한다",
    ),
    ClaimRule(
        "appeal_filing",
        "항소인",
        "항소장 제출",
        "제출 법원",
        "원심법원",
        "359",
        r"(?:항소를(?:함에는|하려면))?항소장(?:은|을)(?P<claim>원심법원|항소법원|항소심법원|대법원)에제출(?:해야|하여야)한다",
    ),
    ClaimRule(
        "objection_filing",
        "항고인",
        "항고장 제출",
        "제출 법원",
        "원심법원",
        "406",
        r"(?:항고를(?:함에는|하려면))?항고장(?:은|을)(?P<claim>원심법원|항고법원|대법원)에제출(?:해야|하여야)한다",
    ),
    ClaimRule(
        "quasi_days",
        "청구인",
        "재판장 등 재판 고지",
        "준항고 청구기간",
        "7일",
        "416",
        r"(?:재판장의재판에대한)?준항고의?청구는재판의고지(?:가)?있(?:는|은)날(?:로)?부터(?P<claim>\d+일)이내에(?:하여야|해야)한다",
        2020,
    ),
    ClaimRule(
        "summary_days",
        "피고인",
        "약식명령 고지",
        "정식재판 청구기간",
        "7일",
        "453",
        r"피고인은약식명령의?고지를받은날(?:로)?부터(?P<claim>\d+일)이내에정식재판을청구할수있다",
    ),
    ClaimRule(
        "immediate_trial",
        "피고인",
        "즉결심판 선고·고지 후 7일 이내",
        "정식재판청구서 제출처",
        "경찰서장",
        "immediate-14",
        r"(?:정식재판을청구하고자하는)?피고인은즉결심판의선고·고지를받은날(?:로)?부터7일이내에정식재판청구서를(?P<claim>경찰서장|법원|검사|판사)에게제출하여야한다",
    ),
    ClaimRule(
        "cost_appeal",
        "소송비용 부담자",
        "본안 재판에 상소하지 않음",
        "소송비용 부담 재판 불복",
        "불허",
        "191",
        r"소송비용부담의재판에대하여는본안의재판에관하여상소하지않는경우에도불복" + PERMIT,
    ),
    ClaimRule(
        "custody_review",
        "체포 피의자",
        "구속 전 체포적부심",
        "보증금 조건부 석방",
        "불허",
        "214-2",
        r"(?:구속적부심사절차와달리)?체포적부심사(?:절차)?에서는보증금납입조건부(?:피의자)?석방결정을"
        + PERMIT,
    ),
    ClaimRule(
        "emergency_approval",
        "사법경찰관",
        "피의자 긴급체포 직후",
        "검사 승인 시점",
        "즉시",
        "200-3",
        r"사법경찰관이피의자를긴급체포한경우에는(?:긴급체포후)?(?P<claim>즉시|\d+시간이내에)(?:검사에게긴급체포의|검사의)승인을(?:받아야|얻어야)한다",
    ),
    ClaimRule(
        "interview_lawyer",
        "피의자신문 참여자",
        "참여 희망 변호인이 2인 이상",
        "우선 지정 주체",
        "피의자",
        "243-2",
        r"(?:피의자)?신문에참여하고자하는변호인이2인이상인(?:경우|때)(?:에는|에)?(?P<claim>피의자|검사|사법경찰관)(?:가|는|이|은)(?:피의자의의견을물어)?신문에참여할변호인(?:1인)?을지정(?:한다|하여야한다)",
    ),
    ClaimRule(
        "stolen_return",
        "법원",
        "피해자 환부 사유가 명백한 압수장물",
        "사건 종결 전 환부",
        "허용",
        "134",
        r"압수한장물은피해자에게환부할이유가명백(?:한때에는|하더라도)피고사건(?:의종결전이라도|이종결되지않는한)피해자에게환부"
        + PERMIT,
    ),
    ClaimRule(
        "waiver",
        "수사기관",
        "환부 대상자가 압수 후 소유권만 포기",
        "환부의무 존속 여부",
        "존속",
        "133 219 94모51",
        r"압수물을환부받을자가압수후그소유권을포기(?:한경우에는|하여실체법상권리를상실하였다면)수사기관의압수물환부의무는(?P<claim>소멸|면제|존속)(?:한다|된다)",
    ),
    ClaimRule(
        "withdraw_charge",
        "검사",
        "항소심",
        "공소취소",
        "불허",
        "255",
        r"항소심에서는검사의공소취소가" + ALLOW,
    ),
    ClaimRule(
        "indictment",
        "검사",
        "하나의 범죄사실 중 일부 기소",
        "공소의 효력 범위",
        "전부",
        "248",
        r"(?:하나의)?범죄사실의일부에대한공소는그(?P<claim>전부|일부)에(?:만)?효력이미친다",
    ),
    ClaimRule(
        "change",
        "법원",
        "공소사실 동일성 유지",
        "검사의 공소장변경 신청 허가",
        "의무",
        "298",
        r"검사의공소장변경(?:허가)?신청이공소사실의동일성을해하지(?:아니하는|않는)한법원은이를허가"
        + DUTY,
    ),
    ClaimRule(
        "petition_records",
        "재정신청인",
        "재정신청사건 심리 중 일반 원칙",
        "관련 서류 및 증거물 열람·등사",
        "불허",
        "262-2",
        r"재정신청사건의심리중에는관련서류및증거물을열람(?:또는|·)등사" + PERMIT,
    ),
    ClaimRule(
        "dismiss_jurisdiction",
        "법원",
        "피고인에 대한 재판권 없음",
        "공소기각 형식",
        "판결",
        "327 328",
        r"피고인에대하여재판권이없을때에는공소기각의?(?P<claim>결정|판결)을하여야한다",
    ),
    ClaimRule(
        "dismiss_no_crime",
        "법원",
        "기재 사실이 참이어도 범죄가 될 사실이 없음",
        "공소기각 형식",
        "결정",
        "327 328",
        r"공소장에기재된사실이진실하다하더라도범죄가될만한사실이포함되지아니한때에는공소기각의?(?P<claim>결정|판결)을하여야한다",
    ),
    ClaimRule(
        "dismiss_duplicate",
        "법원",
        "동일한 법원에 같은 사건 이중기소",
        "후소 공소기각 형식",
        "판결",
        "327 328",
        r"동일한사건에대해동일한법원에이중으로공소가제기된때에는법원으로서는후소에대해공소기각의?(?P<claim>결정|판결)을하여야한다",
    ),
    ClaimRule(
        "dismiss_priority",
        "법원",
        "사물관할 경합으로 심판할 수 없음",
        "공소기각 형식",
        "결정",
        "12 328",
        r"동일사건이사물관할을달리하는여러개의법원에계속된경우에사건을심판하지못하게된법원은당해사건에대해공소기각의?(?P<claim>결정|판결)을하여야한다",
    ),
    ClaimRule(
        "defense_appearance",
        "피고인",
        "소환을 받지 않은 경우",
        "공판준비기일 자진 출석",
        "허용",
        "266-8",
        r"피고인은(?:법원의)?소환이없는때에도공판준비기일에출석" + PERMIT,
    ),
    ClaimRule(
        "preparation",
        "법원",
        "쟁점·증거 정리를 위해 필요함",
        "첫 기일 이후 공판준비절차 회부",
        "있다",
        "266-15",
        r"법원은쟁점및증거의정리를위하여필요한경우에는제1회공판기일후에도사건을공판준비절차에부(?:칠수(?P<claim>있다|없다))",
    ),
    ClaimRule(
        "schedule",
        "재판장",
        "복수 공판기일",
        "일괄 지정 가능성",
        "허용",
        "267-2 procedure-rule-124-2",
        r"재판장은여러공판기일을일괄하여지정" + PERMIT,
    ),
    ClaimRule(
        "victim",
        "법정대리인",
        "범죄 피해자 본인의 신문",
        "증인신문 신청",
        "허용",
        "294-2",
        r"범죄로인한피해자의법정대리인은그피해자에대한증인신문을신청" + PERMIT,
    ),
    ClaimRule(
        "jury_defense",
        "법원",
        "참여재판에서 변호인 없음",
        "직권 변호인 선정",
        "의무",
        "jury-7",
        r"국민참여재판에관하여변호인이없는때에는법원은직권으로변호인을선정" + DUTY,
    ),
    ClaimRule(
        "necessary_defense",
        "법원",
        "국선변호인 선정 사건의 판결 선고만 진행",
        "변호인 없이 선고",
        "허용",
        "282",
        r"국선변호인이선정된사건에서변호인의출석없이(?:는)?판결(?:만)?을선고" + PERMIT,
    ),
    ClaimRule(
        "simple_cancel",
        "법원",
        "자백을 믿을 수 없고 검사 의견 청취",
        "간이공판절차 결정 취소",
        "의무",
        "286-3",
        r"피고인의자백이신빙할수없다고인정될때에는검사의의견을들어간이공판절차(?:의결정을|를)취소"
        + DUTY,
    ),
    ClaimRule(
        "warrant_lapse",
        "법원",
        "면소판결 선고",
        "구속영장 효력",
        "잃는다",
        "331",
        r"면소의?판결이선고된때에는구속영장은효력을(?P<claim>잃는다|잃지않는다|유지한다)",
    ),
    ClaimRule(
        "summary_lapse",
        "법원",
        "약식명령에 대한 정식재판 청구만 있음",
        "약식명령 효력",
        "유지",
        "456",
        r"약식명령에대한정식재판청구가있으면약식명령은효력을(?P<claim>상실|유지)한다",
    ),
    ClaimRule(
        "summary_penalties",
        "법원",
        "검사 청구에 의한 약식명령",
        "허용되는 형의 목록",
        "과료·몰수·벌금",
        "448",
        r"(?:지방)?법원은검사의청구가있는때에는공판절차없이약식명령으로피고인을(?P<claim>(?:벌금|구류|과료|몰수|징역)(?:(?:,|또는|및|·)(?:벌금|구류|과료|몰수|징역)){2})에처할수있다",
    ),
    ClaimRule(
        "summary_heavier",
        "법원",
        "피고인이 정식재판 청구",
        "약식명령보다 중한 형종 선고",
        "불허",
        "457-2",
        r"피고인이정식재판을청구한사건에대하여는(?:정식재판절차에서)?약식명령의형보다중한종류의형을선고"
        + PERMIT,
        2018,
    ),
    ClaimRule(
        "consent",
        "피고인",
        "증거조사 완료 전",
        "증거동의 취소 또는 철회",
        "허용",
        "318 2004도4428",
        r"증거동의의의사표시는증거조사가완료되기전까지취소또는철회" + PERMIT,
    ),
    ClaimRule(
        "partial_consent",
        "당사자",
        "내용 분리가 가능한 서류",
        "일부 증거동의",
        "허용",
        "318 90도1303",
        r"서류의기재내용이가분적인경우에는서류의일부에대한증거동의도" + ALLOW,
    ),
    ClaimRule(
        "defense_consent",
        "변호인",
        "피고인의 명시적 의사에 반하지 않음",
        "대리 증거동의",
        "허용",
        "318 99도2029",
        r"(?:변호인은)?피고인의명시(?:한|적)의사에반하지않는한(?:변호인은)?피고인을대리하여증거(?:로함에동의|동의를)"
        + PERMIT,
    ),
    ClaimRule(
        "immediate_support",
        "법원",
        "즉결심판절차",
        "자백보강법칙",
        "배제",
        "immediate-10 310",
        r"즉결심판절차에서는(?:｢형사소송법｣제310조의)?자백의?보강법칙이" + APPLY,
    ),
    ClaimRule(
        "support_count",
        "법원",
        "실체적 경합범",
        "각 죄의 독립된 자백보강",
        "필요",
        "310 2007도10937",
        r"실체적경합범의각죄에대하여는각각보강증거가(?P<claim>필요하다|필요하지않다|필요없다)",
    ),
    ClaimRule(
        "party_defense",
        "법원",
        "공범인 공동피고인의 독립된 진술",
        "다른 피고인 자백의 보강 가능성",
        "있다",
        "310 90도1939",
        r"(?:공범인)?공동피고인의자백은피고인의자백에대한보강증거가될수(?P<claim>있다|없다)",
    ),
    ClaimRule(
        "interpreter",
        "법원",
        "제척사유 있는 통역인의 통역",
        "증인신문조서의 유죄 증거 사용",
        "불허",
        "17 25 2010도13583",
        r"제척사유가있는통역인이통역한증인의증인신문조서는유죄인정의증거로사용" + PERMIT,
    ),
    ClaimRule(
        "exclude",
        "법원",
        "위법수집증거배제법칙 범위",
        "진술 및 비진술증거 모두",
        "적용",
        "308-2 2007도3061",
        r"위법수집증거배제법칙은진술증거와비진술증거모두에" + APPLY,
    ),
    ClaimRule(
        "revocation",
        "법원",
        "공소사실 동일성 결여 등 허가결정이 위법함",
        "공소장변경 허가의 직권 취소",
        "허용",
        "298 2001도116",
        r"(?:공소사실의동일성이인정되지않는(?:등의사유로)?공소장변경허가결정에위법사유가있는경우에(?:는)?공소장변경허가를한법원이?스스로이를|법원이공소장변경을허가한후에는공소사실과동일성이인정되지않는등의사유로공소장변경이위법하다고인정한경우라도그허가결정을)취소"
        + PERMIT,
    ),
    ClaimRule(
        "defense_time",
        "법원",
        "공소장변경으로 피고인 불이익 증가 우려",
        "결정에 의한 공판절차 정지",
        "허용",
        "298",
        r"공소장변경으로피고인의불이익이증가할염려가있다고인정하는때에는법원은결정으로공판절차를정지"
        + PERMIT,
    ),
    ClaimRule(
        "late_evidence",
        "법원",
        "고의로 늦은 증거신청이 공판 완결을 지연함",
        "각하 형식",
        "결정",
        "294",
        r"법원은검사,피고인또는변호인이고의로증거를뒤늦게신청함으로써공판의완결을지연하는것으로인정할때에는직권또는상대방의신청에따라(?P<claim>판결|결정|명령)으로써?이를각하할수있다",
    ),
    ClaimRule(
        "pretrial_appeal",
        "신청인",
        "공판준비기일 지정 신청에 관한 결정",
        "즉시항고",
        "불허",
        "266-7",
        r"(?:검사,피고인또는변호인은법원에대하여공판준비기일의지정을신청할수있고,이경우당해신청|공판준비기일(?:의)?지정신청)에관한법원의결정에대하여는즉시항고를?"
        + PERMIT,
    ),
    ClaimRule(
        "evidence_appeal",
        "당사자",
        "법원 증거결정의 법령 위반",
        "준항고",
        "불허",
        "403 416",
        r"법원의증거결정에대해서는법령위반이있음을이유로해서준항고" + PERMIT,
    ),
    ClaimRule(
        "warrant_appeal",
        "불복 당사자",
        "수사단계 구속영장 청구에 대한 재판",
        "준항고",
        "불허",
        "416 precSeq-84875",
        r"구속영장청구에대한재판에대하여는준항고를?" + PERMIT,
    ),
    ClaimRule(
        "arrest_standing",
        "피의자",
        "체포적부심사 청구 자격",
        "체포영장을 전제로 한 한정",
        "비한정",
        "214-2",
        r"체포영장에의하여체포된피의자(?P<claim>만이|도)체포적부심사를청구할수있다",
    ),
    ClaimRule(
        "submission",
        "수사기관",
        "현행범 체포현장 소지자의 임의제출",
        "영장 없는 압수",
        "허용",
        "218 precSeq-232787",
        r"현행범체포현장에서소지자가임의로제출하는물건은영장없이압수하는것이" + ALLOW,
        2021,
    ),
    ClaimRule(
        "followup_warrant",
        "수사기관",
        "범죄현장에서 소유자의 적법한 임의제출에 의한 압수",
        "별도 사후영장 필요",
        "없다",
        "218 precSeq-232787",
        r"범죄현장에서소유자가임의로제출하는물건을영장없이압수한경우,검사나사법경찰관은별도로사후에영장을받을필요가(?P<claim>있다|없다)",
        2021,
    ),
    ClaimRule(
        "authority",
        "변호인",
        "선임신고 없이 변호인 명의로 재항고장 제출",
        "재항고 효력",
        "없다",
        "32 2017모1377",
        r"변호인선임신고서를제출하지않은변호인이변호인명의로재항고장을제출한경우,적법·유효한재항고의효력이(?P<claim>있다|없다)",
    ),
    ClaimRule(
        "oppose",
        "피고인·검사",
        "검사와 피고인 쌍방이 항소한 경우 일반 원칙",
        "불이익변경금지",
        "배제",
        "368",
        r"(?:검사와피고인|피고인과검사)쌍방이항소한사건에대하여는불이익변경금지의?원칙이" + APPLY,
    ),
    ClaimRule(
        "petition_time",
        "법원",
        "재정신청서 송부 후 결정까지 일반 규정",
        "고등법원 심리 기간",
        "3개월",
        "262",
        r"고등법원은재정신청서를송부받은날부터(?P<claim>\d+개월)이내에항고의절차에준하여기각또는공소제기의결정을하여야하고,필요한때에는증거를조사할수있다",
    ),
    ClaimRule(
        "judgment_time",
        "법원",
        "선고기일을 따로 정하는 특별한 사정",
        "변론종결 후 선고기일 상한",
        "14일",
        "318-4",
        r"판결의선고는변론을종결한기일에하여야하고,특별한사정이있는때라도그선고기일은변론종결후(?P<claim>\d+일)이내로지정되어야한다",
    ),
    ClaimRule(
        "preserve_appeal",
        "피의자",
        "제1회 공판기일 전 증거보전 청구기각",
        "항고기간",
        "3일",
        "184",
        r"(?:피고인뿐만아니라피의자도제1회공판기일전에한하여판사에게증거보전을청구할수있고,청구기각의결정에대하여는|증거보전청구를기각하는결정에대하여는)(?P<claim>\d+일)이내에항고할수있다",
    ),
    ClaimRule(
        "withdraw_complaint",
        "고소권자",
        "친고죄 제1심 판결 선고 후",
        "고소취소 효력",
        "없다",
        "232",
        r"친고죄의고소를제1심판결선고후에취소한경우에는고소취소의효력이(?P<claim>있다|없다)",
    ),
    ClaimRule(
        "family_complaint",
        "법정대리인",
        "피해자 본인의 고소권이 소멸함",
        "독립 고소권 행사 가능성",
        "허용",
        "225",
        r"피해자의법정대리인은그피해자본인의고소권이소멸하더라도고소권을행사" + PERMIT,
    ),
    ClaimRule(
        "statute_abroad",
        "범인",
        "국외 범행 후 형사처분을 피하려 국외 체류 계속",
        "공소시효 진행",
        "정지된다",
        "253",
        r"범인이국외에서범죄를저지르고형사처분을면할목적으로국외에서체류를계속하는경우에도공소시효는(?P<claim>정지된다|정지되지않는다)",
    ),
    ClaimRule(
        "warrantless_access",
        "피의자",
        "긴급체포 등 영장에 의하지 않은 체포",
        "체포적부심사 청구권",
        "가진다",
        "214-2",
        r"긴급체포등체포영장에의하지아니하고체포된피의자의경우에도헌법과｢형사소송법｣의규정에따라체포적부심사를청구할권리를(?P<claim>가진다|가지지않는다)",
    ),
)

# Context for a backward reference is a topic only. Do not import the earlier
# choice's truth, other choices' arguments or any part of an answer key.
WRITING = re.compile(
    r"(?P<person>甲|乙|丙|참고인|증인)(?:이|가)소재불명이므로(?P=person)의진술서는"
    r"특히신빙할수있는상태에서작성되었음이증명된경우에한해증거능력이"
    r"(?P<claim>인정된다|인정되지않는다)"
)
STANDARD = re.compile(
    r"(?:위[①-⑤]의|(?:형사소송법)?제314조의?)특신상태의증명은"
    r"(?:단지)?(?:그러할)?개연성이있다는정도로(?:는)?(?P<claim>충분하다|부족하다|충분하지않다)"
)


def reliability(s, referent):
    if match := WRITING.fullmatch(s):
        return dict(
            topic="unavailable_writer",
            actor="법원",
            condition="소재불명 진술자의 진술서",
            effect="증거능력의 필요조건으로 특신상태 증명 요구",
            claim=MODAL[match["claim"]],
            expected="인정",
            references=["314", "2012도725"],
            since=None,
            date_hold=False,
        )
    m = STANDARD.fullmatch(s)
    if m and (not s.startswith("위") or WRITING.fullmatch(referent)):
        return dict(
            topic="reliability_standard",
            actor="법원",
            condition="제314조 특신상태의 증명",
            effect="단순 개연성으로 충분한지",
            claim="충분" if m["claim"] == "충분하다" else "부족",
            expected="부족",
            references=["314", "2012도725"],
            since=None,
            date_hold=False,
        )


# The general period and the method of calculating its start are separate issues.
PERIOD = re.compile(
    r"(?P<kind>항소|상고|즉시항고)의?(?:제기)?기간은(?P<n>[0-9]{1,4})(?P<unit>일|주일)(?:로한다|이다)"
)
DEADLINES = {
    "항소": ("358", 7, None),
    "상고": ("374", 7, None),
    "즉시항고": ("405", 7, 2020),
}


def deadline(s, year):
    if m := PERIOD.fullmatch(s):
        kind = m["kind"]
        ref, expected, since = DEADLINES[kind]
        days = int(m["n"]) * (7 if m["unit"] == "주일" else 1)
        return dict(
            topic="appeal_period",
            actor=kind + "인",
            condition=kind + " 일반 규정",
            effect="제기기간",
            claim=f"{days}일",
            expected=f"{expected}일",
            references=[ref],
            since=since,
            date_hold=bool(since and (not year or year < since)),
        )


def analyze(
    body,
    year=None,
    prior=None,
    *,
    ordered=False,
    scope="general",
    retriever=None,
    passage=None,
    _atomic=False,
):
    s = compact(body)
    pointer = re.match(r"위([①-⑤])의", s)
    target = CIRCLED.index(pointer[1]) + 1 if pointer else None
    context = compact((prior or {}).get(target, "")) if target else ""
    end = END.search(s)
    frame = dict(
        structure=extract(s),
        actors=list(dict.fromkeys(ACTOR.findall(s))),
        modality=MODAL[end[0]] if end else None,
        quantities=[dict(value=n, unit=u, limit=l or None) for n, u, l in QUANTITY.findall(s)],
        referent=target,
        conditional=bool(re.search("경우|때에|한하여|한해|이라면|하더라도|전까지", s)),
        exception=bool(re.search("다만|예외|특별한사정|제외하고", s)),
        method=None,
        comparisons=[],
    )
    if len(s) < 2:
        frame["hold"] = "fragment"
        return frame, []
    if not _atomic and not ordered and scope == "general" and year:
        combined = compose(s, year, passage, prior, analyze)
        if combined:
            frame.update(method="composition", operator=combined["operator"], hold=None)
            frame["case" if passage else "composition"] = combined
            return frame, [
                dict(
                    rule="case.compose" if passage else "kb.compose",
                    truth=combined["truth"],
                    references=combined["references"],
                    reason="각 절을 독립적으로 검증한 뒤 "
                    + ("모두" if combined["operator"] == "all" else "하나 이상")
                    + " 충족하는지 확인했다.",
                )
            ]
    if passage is not None:
        if not isinstance(passage, str) or not passage.strip() or ordered or scope != "general":
            raise ValueError("expected one narrative and an ordinary option")
        proof = prove(passage, s, year, {k: compact(v) for k, v in (prior or {}).items()})
        frame.update(
            method="subsumption",
            case=proof,
            hold="case_context" if proof["truth"] is None else None,
        )
        if frame["hold"]:
            return frame, []
        reasons = [
            f"{step['id']} 판단값 {step['value']}, 선지 주장 {step['claim']}"
            for step in proof["steps"]
            if "claim" in step
        ]
        return frame, [
            dict(
                rule="case." + proof["topic"],
                truth=proof["truth"],
                references=proof["references"],
                reason=" / ".join(reasons),
            )
        ]
    link = reliability(s, context)
    if re.search(r"[①-⑤]", s) and not link:
        frame["hold"] = "reference_review"
        return frame, []
    comparisons = []
    use_search = not ordered and scope == "general"
    parts = clauses(s) if use_search else [s]
    if use_search and len(parts) > 1 and (whole := align(s, year)):
        comparisons = whole
        parts = []
    if len(parts) > 4:
        frame["hold"] = "compound_review"
        return frame, []
    for part in parts:
        relations = set() if ordered else resolve(part, scope)
        if not relations and scope == "simplified":
            relations = resolve(part, "general")
        if len(relations) > 1:
            frame["hold"] = "ambiguous_relation"
            return frame, []
        if relations:
            key, polarity = next(iter(relations))
            comparisons.append(compare(key, "긍정" if polarity == "+" else "부정", year))
            frame["scope"] = scope
        elif scope not in ("general", "simplified"):
            frame["hold"] = "unresolved_property"
            return frame, []
        elif matched := match(part, year, ordered=ordered):
            comparisons.extend(matched)
        elif use_search:
            aligned = align(part, year)
            if aligned == [] and len(parts) == 1:
                aligned = infer(part, year)
                if aligned == []:
                    aligned = ground(part, year)
            if aligned is None:
                frame["hold"] = "ambiguous_relation"
                return frame, []
            if aligned:
                comparisons.extend(aligned)
            elif len(parts) > 1:
                frame["hold"] = "compound_review"
                return frame, []
        elif len(parts) > 1:
            frame["hold"] = "compound_review"
            return frame, []
    if comparisons:
        frame.update(
            method=(
                "entailment"
                if any(c.get("alignment") == "entailment" for c in comparisons)
                else (
                    "structure"
                    if any(c.get("binding") for c in comparisons)
                    else "analogy" if any("alignment" in c for c in comparisons) else "knowledge"
                )
            ),
            knowledge_version=VERSION,
            comparisons=comparisons,
            operator="all" if len(comparisons) > 1 else "single",
        )
        if any(c["date_hold"] for c in comparisons):
            frame["hold"] = "date_review"
            return frame, []
        frame["hold"] = None
        refs = list(dict.fromkeys(r for c in comparisons for r in c["references"]))
        reasons = [
            f'검토 조건은 ‘{c["condition"]}’이다. ‘{c["effect"]}’에 관한 선지의 주장은 ‘{c["claim"]}’이고 판단 기준은 ‘{c["expected"]}’이다.'
            for c in comparisons
        ]
        return frame, [
            dict(
                rule="kb." + ("+".join(c["topic"] for c in comparisons)),
                references=refs,
                reason=" ".join(reasons),
                truth=all(c["matched"] for c in comparisons),
            )
        ]
    if ordered:
        frame["hold"] = "order_review"
        return frame, []
    # Do not evaluate only the last sentence of a qualification or quotation.
    if re.search(r"[다됨][.。].|다만,?|예외적으로|경우를제외하고는|라는주장|라고가정", s):
        frame["hold"] = "compound_review"
        return frame, []
    link = link or deadline(s, year)
    comparisons = [link] if link else [c for rule in TESTS if (c := rule.parse(s, year))]
    frame["comparisons"] = comparisons
    if any(c["date_hold"] for c in comparisons):
        frame["hold"] = "date_review"
        return frame, []
    hits = []
    for c in comparisons:
        value = c["claim"] == c["expected"]
        reason = f'{c["condition"]}에서 {c["effect"]}에 관한 선지의 값은 ‘{c["claim"]}’, 검토 기준은 ‘{c["expected"]}’이다.'
        if c["topic"] == "reliability_standard":
            reason = "특신상태는 합리적 의심을 배제할 정도로 증명해야 한다. 단순한 개연성만으로는 부족하다."
        hits.append(dict(rule=c["topic"], references=c["references"], reason=reason, truth=value))
    if not comparisons:
        hits = arguments(body)
    if not hits and use_search:
        frame["suggestions"] = [
            dict(topic=k, similarity=v)
            for k, v in (retriever or index()).rank(s, "general")[:3]
            if v >= 0.15
        ]
    frame["hold"] = None if hits else "no_rule"
    frame["method"] = "comparison" if comparisons else "pattern" if hits else None
    return frame, hits


def is_order_stem(stem):
    return bool(
        re.fullmatch(
            r"(?:통상적인|일반적인)?공판기일의?절차(?:진행)?을?(?:순서대로|의순서를)(?:바르게|옳게)나열한것은",
            compact(stem).rstrip("?"),
        )
    )


def analyze_units(q, units, *, retriever=None):
    spec = task(q.get("stem", ""))
    prior = {}
    passage = (
        q["passage"]
        if not spec and not is_order_stem(q.get("stem", "")) and case_passage(q)
        else None
    )
    options = {u["id"]: u for u in q["units"] if u["kind"] == "option"}
    for uid, body, origin in units:
        option = options.get(uid)
        index = int(option["label"]) if option and re.fullmatch("[1-5]", option["label"]) else None
        available = {i: b for i, b in prior.items() if index and i < index}
        ordered = bool(option and is_order_stem(q.get("stem", "")))
        frame, hits = analyze(
            body,
            q["paper"]["year"],
            available,
            ordered=ordered,
            passage=passage,
            retriever=retriever,
            scope=spec.scope if spec else "general",
        )
        if index:
            prior[index] = body
        yield uid, body, origin, frame, hits
