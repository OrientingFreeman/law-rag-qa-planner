"""Reviewed propositions with independent evidence, scope and effect checks.

No answer, question identifier, search rank or model score is a premise.
"""

from dataclasses import dataclass
import re

from .exam_procedural_rules import PROCEDURE, TEXTS
from .exam_provisions import resolve as resolve_provision
from .exam_conditions import PREDICATE, UNAVAILABLE, asks_unavailability
from .exam_holdings import HOLDINGS, QUOTES
from .exam_excerpts import resolve as resolve_excerpt
from .exam_entailment import YES, NO
from .exam_authorities import compare_registry
from .exam_evidence_frames import Proof
from .exam_precedent_sources import catalog, verify, supplement_catalog
from .exam_precedents import PrecedentIndex
from .exam_requirement_alignment import bind, step, usable
from .exam_sources import manifest, verify as verify_law, fingerprint

VERSION = "kr.criminal.reviewed.34"


def compact(text):
    # Keep internal sentence boundaries, names, exceptions and all quantities.
    s = re.sub(r"\s+", "", text).removesuffix(".").replace("ㆍ", "·")
    s = re.sub(r"(?<![0-9]),|,(?![0-9])", "", s)
    for old, new in (
        ("에관해", "에관하여"),
        ("에대해", "에대하여"),
        ("하여야", "해야"),
        ("할수는없다", "할수없다"),
        ("하지아니하면", "하지않으면"),
        ("하지아니하는", "하지않는"),
        ("하지아니하였다", "하지않았다"),
        ("하지아니한다", "하지않는다"),
        ("되지아니한다", "되지않는다"),
        ("아니하여", "않아"),
        ("아니하더라도", "않더라도"),
    ):
        s = s.replace(old, new)
    return s


@dataclass(frozen=True)
class Rule:
    name: str
    sources: tuple  # (article or case row, mandatory contiguous text)
    scope: str
    expected: str
    opposite: str
    tail: str = ""

    def pattern(self):
        return re.compile(
            f"(?P<scope>{self.scope})(?:(?P<expected>{self.expected})|(?P<opposite>{self.opposite}))(?:{self.tail})"
        )


CAN = ("할수있다", "할수없다|하지못한다")
MUST = ("해야한다", "할필요가없다|하지않아도된다|할의무가없다")
PARTIES = "(?:검사|피고인|피의자|변호인|검사피고인피의자또는변호인)"


def provision(ref, anchor):
    return "cpa." + ref, anchor


# Enumerated rights are distributive. A joint act, a different actor or
# an altered qualification requires a different proof.
TRIAL = (
    Rule(
        "record_access",
        (
            provision(
                "35.1",
                "피고인과 변호인은 소송계속 중의 관계 서류 또는 증거물을 열람하거나 복사할 수 있다",
            ),
        ),
        "(?:피고인|변호인)은소송계속중의관계(?:서류또는증거물|서류|증거물)을(?:열람하거나복사|열람·복사|열람|복사)",
        *CAN,
    ),
    Rule(
        "direct_examination",
        (
            provision("163.1", "피고인 또는 변호인은 증인신문에 참여할 수 있다"),
            provision("161-2.1", "변호인 또는 피고인이 먼저 이를 신문하고"),
        ),
        "피고인은(?:증인신문에참여할수있으나)?증인을직접신문",
        CAN[0],
        "(?:할수없고그를대신하여변호인이신문해야한다|할수없다)",
    ),
    Rule(
        "charge_identity",
        (
            provision("254.3", "피고인의 성명 기타 피고인을 특정할 수 있는 사항"),
            provision("248.1", "검사가 피고인으로 지정한 자에게만 미친다"),
            provision("246.0", "공소는 검사가 제기"),
        ),
        "(?:검사는공소장에피고인을특정할수있는사항을기재해야하고)?공소(?:제기)?의효력은검사가피고인으로지정한(?:사람|자)에게만",
        "미친다",
        "미치지않는다",
    ),
    Rule(
        "preserve_testimony",
        (
            provision("184.1", "검사, 피고인, 피의자 또는 변호인"),
            provision("184.1", "압수, 수색, 검증, 증인신문 또는 감정"),
        ),
        PARTIES
        + "[은는]미리증거를보전하지않으면그증거를사용하기곤란한사정이(?:있음을이유로|있는때에는)(?:제1회공판기일전이라도)?판사에게(?:제3자인참고인에대한)?증인신문을청구",
        *CAN,
    ),
    Rule(
        "preserve_methods",
        (provision("184.1", "압수, 수색, 검증, 증인신문 또는 감정"),),
        PARTIES
        + "[은는]미리증거를보전하지않으면그증거를사용하기곤란한사정이있는때라도제1회공판기일전피고인신문을증거보전방법으로청구",
        *CAN[::-1],
    ),
    Rule(
        "simplified_revocation",
        (
            provision("286-2.0", "간이공판절차"),
            provision("286-3.0", "현저히 부당하다고 인정할 때에는 검사의 의견을 들어"),
        ),
        "법원은간이공판절차의결정을한사건에대하여간이공판절차로심판하는것이현저히부당하다고인정할때에는",
        "검사",
        "피고인또는변호인|피고인|변호인",
        "의의견을들어그결정을취소해야한다",
    ),
    Rule(
        "pretrial_issues",
        (
            provision("266-9.1", "사건의 쟁점을 정리하는 행위"),
            provision(
                "266-9.1", "신청된 증거와 관련하여 입증 취지 및 내용 등을 명확하게 하는 행위"
            ),
        ),
        "법원은공판준비절차에서(?:공소사실과관련하여주장할내용을명확히하여사건의쟁점을정리하는행위를할수있으나)?신청된증거와관련하여입증취지를명확하게",
        "할수있다",
        "(?:할수없다|하는것은증거조사절차의핵심적인부분이므로공판준비절차에서이를행할수없다)",
    ),
    Rule(
        "leap_appeal",
        (
            provision("372.0", "제1심판결에 대하여 항소를 제기하지 아니하고 상고를 할 수 있다"),
            provision("372.0", "법령의 적용에 착오가 있는 때"),
        ),
        "제1심법원이결정으로인정한사실에대하여법령을적용하지않았거나법령의적용에착오가있는경우그결정은비약적상고의대상이",
        "되지않는다",
        "된다",
    ),
)


# A reason-giving duty on non-prosecution is distinct from notifying the
# result. Non-opposition to a petition is not affirmative consent.
DISCLOSURE = (
    Rule(
        "petition_consent",
        (
            provision(
                "260.1",
                "제126조의 죄에 대하여는 피공표자의 명시한 의사에 반하여 재정을 신청할 수 없다",
            ),
        ),
        "(?:피의사실을공표한자를고발한자|피의사실공표죄의고발인)는피고발자에대한불기소처분이내려진경우(?:피의사실이공표된자|피공표자)의",
        "명시한의사에반하여재정신청을할수없다",
        "동의가있어야만재정신청을할수있다",
    ),
    Rule(
        "disposition_reasons",
        (
            provision("259.0", "공소를 제기하지 아니하는 처분"),
            provision("259.0", "7일 이내에 고소인 또는 고발인에게 그 이유를 서면으로 설명"),
        ),
        "검사는고발있는사건에관하여공소를",
        "제기하지아니하는|제기하지않는",
        "제기하는",
        "처분을한경우에고발인의청구가있는때에는7일이내에고발인에게그이유를서면으로설명해야한다",
    ),
    Rule(
        "offered_material",
        (
            provision("266-3.1", "검사가 증거로 신청할 서류등"),
            provision("266-3.1", "피고인 또는 변호인은 검사에게"),
        ),
        "검사가신청할예정인증거이면(?:피고인에게불리한증거는물론)?유리한증거라도피고인또는변호인은검사에게증거개시를요구",
        *CAN,
    ),
    Rule(
        "sentencing_material",
        (provision("266-3.1", "공소사실의 인정 또는 양형에 영향을 미칠 수 있는"),),
        "(?:공소사실의인정이아닌)?양형에만영향을미칠수있는서류또는물건에대하여도피고인또는변호인은검사에게증거개시를요구",
        *CAN,
    ),
    Rule(
        "catalogue_access",
        (
            provision("266-3.2", "거부하거나 그 범위를 제한할 수 있다"),
            provision("266-3.5", "목록에 대하여는 열람 또는 등사를 거부할 수 없다"),
        ),
        "검사는(?:국가안보증인보호증거인멸수사장애등에관한상당한이유가있다면서류등의열람·등사·교부를거부·제한할수는있지만그|서류등의)목록의열람·등사를거부",
        *CAN[::-1],
    ),
    Rule(
        "compulsion_sanction",
        (provision("266-4.5", "해당 증인 및 서류등에 대한 증거신청을 할 수 없다"),),
        "검사가(?:피고인또는변호인의신청에따른)?법원의열람·등사·교부명령을불이행한경우",
        "검사는해당증인및서류등에대한증거신청을할수없다",
        "법원은공소제기절차의위법·무효를이유로공소기각판결을해야한다",
    ),
)

HEARING = (
    Rule(
        "attendance_exception",
        (
            provision("276.0", "특별한 규정이 없으면 개정하지 못한다"),
            provision("277-2.1", "인치가 불가능하거나 현저히 곤란하다고 인정되는 때"),
        ),
        "구속된피고인이정당한사유없이출석을거부하였다면교도관에의한인치가불가능하거나현저히곤란하다고",
        "인정되는경우에는",
        "인정되지않더라도",
        "피고인의출석없이개정할수있다",
    ),
    Rule(
        "witness_compulsion",
        (
            provision("146.0", "누구든지 증인으로 신문할 수 있다"),
            provision("152.0", "증인은 구인할 수 있다"),
        ),
        "법원은(?:법률에다른규정이없으면누구든지증인으로신문할수있고)?정당한사유없이법원의소환에응하지않는증인을",
        "구인",
        "구속|구금",
        "할수있다",
    ),
    Rule(
        "examination_order",
        (
            provision("161-2.1", "먼저 이를 신문하고 다음에"),
            provision("161-2.3", "신문순서를 변경할 수 있다"),
        ),
        "(?:증인신문은증인신청을한당사자가먼저주신문을하고그다음에반대당사자가반대신문을하는교호신문의방식으로해야하고)?재판장[이은](?:필요하다고인정하면)?신문순서를변경",
        *CAN,
    ),
    Rule(
        "change_of_judge",
        (
            provision("301.0", "판결의 선고만을 하는 경우에는 예외"),
            provision("301-2.0", "이의가 없는 때에는"),
        ),
        "(?:법원은)?공판개정후판사의경질(?:\\(更迭\\))?이있는때에는공판절차를갱신(?:\\(更新\\))?해야하지만",
        "판결선고만하는경우는예외이다",
        "검사피고인또는변호인의이의가없거나판결선고만하는경우는예외이다",
    ),
    Rule(
        "delegated_warrant",
        (
            provision("77.3", "수탁판사는 구속영장을 발부"),
            provision("85.2", "이를 발부한 판사에게 인치"),
            provision("78.1", "그 피고인임에 틀림없는가"),
            provision("78.2", "신속히 지정된 장소에 송치"),
        ),
        "(?:수소법원의촉탁을받은)?수탁판사가발부한구속영장을집행하는경우피고인을",
        "수탁판사",
        "수소법원",
        "에게인치해야하고수탁판사는피고인을지정된장소에송치해야한다",
    ),
    Rule(
        "custody_jurisdiction",
        (
            provision("105.0", "구속기간의 갱신, 구속의 취소, 보석"),
            provision("105.0", "소송기록이 원심법원에 있는 때에는 원심법원이"),
        ),
        "(?:상소기간중이나상소중인사건에관하여|상소중)(?:피고인에게유리한구속취소보석구속집행정지의결정은소송기록이있는원심법원이할수있지만피고인에게불리한|소송기록이원심법원에있는경우)구속기간의갱신(?:보석취소구속집행정지취소)?의결정은",
        "원심법원",
        "상소법원",
        "이해야한다",
    ),
    Rule(
        "jurisdiction_inquiry",
        (provision("1.0", "법원은 직권으로 관할을 조사하여야 한다"),),
        "(?:관할권의존재는소송조건이므로)?법원은직권으로관할을조사",
        *MUST,
    ),
)

# A declaration licensing one point of law must be tied to the holding,
# not to a quoted litigant's argument or a passing citation in the reasons.
PERSONATION = "(?:피의자가|피고인이)(?:타인|다른사람)의성명을모용한"
CORRECT = "검사가공소장의피고인표시를정정"
REPORT = "공판조서의기재가명백한오기인경우를제외하고(?:는)?"
DEFENCE = "피고인의방어권행사에실질적(?:인)?불이익을초래할염려가"
ORIGINAL = (
    Rule(
        "identity_leave",
        (("p603959.1", "공소장변경의 절차를 밟을 필요가 없고 법원의 허가도 필요로 하지 아니한다"),),
        PERSONATION
        + "경우"
        + CORRECT
        + "함에있어(?:공소장변경의절차를밟을필요는없지만)?법원의허가",
        "(?:를요하지않는다|가필요없다)",
        "(?:를요한다|가필요하다)",
    ),
    Rule(
        "identity_uncorrected",
        (
            ("p603959.1", "당사자의 표시상의 착오"),
            ("p603959.2", "모용관계를 바로잡지 아니한 경우"),
            ("p603959.2", "공소기각의 판결을 선고하여야 하고"),
        ),
        PERSONATION
        + "사실이공판심리중에밝혀졌는데도"
        + CORRECT
        + "하여모용관계를바로잡지(?:아니하면|않으면)법원은",
        "공소기각(?:의)?판결",
        "무죄판결|면소판결|공소기각결정",
        "을(?:선고)?해야한다",
    ),
    Rule(
        "minutes_conclusive",
        (
            ("p113476.1", "공판조서의 기재가 명백한 오기인 경우를 제외"),
            ("p113476.1", "반증이 허용되지 않는 절대적인 것"),
            provision("56.0", "조서만으로써 증명한다"),
        ),
        REPORT
        + "공판기일의소송절차로서공판조서에기재된것은(?:그)?조서만으로써증명(?:이되지만|해야하고)그증명력은(?:공판조서이외의자료에의한반증이허용되지않는)?절대적인",
        "것이다",
        "것은아니다",
    ),
    Rule(
        "unamended_prejudice",
        (
            ("p118228.3", "방어권 행사에 실질적 불이익을 초래할 염려가 없다고 인정되는 때"),
            ("p116532.1", "공소사실과 기본적 사실이 동일한 범위"),
        ),
        "법원은(?:심리의경과에비추어)?"
        + DEFENCE
        + "있다고인정되더라도공소장을변경하지않고공소사실의동일성이인정되는범위내라면직권으로공소사실과다른범죄사실을인정",
        *CAN[::-1],
    ),
    Rule(
        "panel_retains",
        (
            ("p169091.1", "사건을 단독판사에게 재배당할 수 없는데도"),
            provision("8.2", "합의부 관할사건으로 변경된 경우"),
        ),
        "(?:제1심에서)?합의부의?관할사건이공소장변경에의하여단독판사관할사건으로변경된경우합의부는(?:이를|사건을)단독판사에게재배당",
        "할수없다|해서는안된다",
        "해야한다|할수있다",
    ),
    Rule(
        "arrest_missing_requirements",
        (
            (
                "p81638.1",
                "요건을 갖추지 못한 긴급체포는 법적 근거에 의하지 아니한 영장 없는 체포로서 위법한 체포",
            ),
        ),
        "(?:그)?요건을갖추지못한긴급체포는(?:법적근거에의하지아니한영장없는체포(?:에해당하므로|로서))?",
        "위법하다|위법한체포에해당한다",
        "적법하다|적법한체포에해당한다",
    ),
    Rule(
        "impeachment_use",
        (
            ("p113164.1", "탄핵증거는 범죄사실을 인정하는 증거가 아니어서"),
            provision("318-2.1", "증명력을 다투기 위하여"),
        ),
        "탄핵증거는(?:진술의증명력을감[쇄쇠]하기위하여인정되는것이므로)?범죄사실(?:또는그간접사실)?을인정하는증거로사용하는것은",
        "허용되지않는다",
        "허용된다",
    ),
)

OFFSITE = "수사기관사무실등으로옮겨복제·탐색·출력"
PARTICIPATION = (
    ("p209207.2", "변호인에게 참여의 기회를 보장하고"),
    ("p209207.2", "복제·탐색·출력하는 경우에도"),
)
DIGITAL = (
    Rule(
        "offsite_copy",
        PARTICIPATION,
        "전자정보가담긴저장매체에대한압수·수색과정에서범위를정하여출력(?:·|또는)복제하는방법이불가능하거나압수의목적을달성하기에현저히곤란한예외적인사정이인정되어그전자정보의복제본을"
        + OFFSITE
        + "하는경우그과정에피압수자(?:나|또는)변호인이참여할기회가보장",
        "되어야한다",
        "될필요가없다|되지않아도된다",
    ),
    Rule(
        "offsite_warrant",
        PARTICIPATION,
        "전자정보가담긴저장매체(?:또는하드카피·이미징등형태)?를"
        + OFFSITE
        + "을통하여압수·수색영장을집행하는경우에도그과정에서피압수자(?:또는|나)변호인에게참여의기회를보장",
        *MUST,
    ),
    Rule(
        "unrelated_discovery",
        (
            ("p209207.5", "더 이상의 추가 탐색을 중단하고"),
            ("p209207.5", "별도의 범죄혐의에 대한 압수·수색영장을 발부받은 경우에 한하여"),
        ),
        "(?:영장에의하여디지털정보를압수하거나수색하는경우에도피의사건과관계가있다고인정할수있는것에한정하여압수·수색할수있고|전자정보를적법하게탐색하다가)해당사건과무관한별건범죄의증거를우연히발견한경우라면(?:반드시)?(?:새로운|별도의)영장이",
        "필요하다",
        "필요없다|필요하지않다",
    ),
    Rule(
        "third_party_scope",
        (
            (
                "p219709.2",
                "피의자가 소유·관리하는 정보저장매체를 피의자 아닌 피해자 등 제3자가 임의제출",
            ),
            ("p219709.2", "구체적·개별적 연관관계가 있는 전자정보에 한하여"),
        ),
        "피의자가소유·관리하는정보저장매체를(?:피해자등)?제3자가(?:그정보저장매체내전자정보전반을일괄하여임의제출한다는의사를밝힌경우에는|임의제출한경우)임의제출의동기가된범죄혐의사실과구체적·개별적연관관계가없는전자정보(?:라도|는)압수의대상이",
        "되지않는다",
        "된다",
    ),
)

# Review of prosecution, identity and admissibility. In a compound negative,
# both consequences must be explicitly attributed to the same premise.
INVOLVEMENT = "(?:범죄의피해자인검사가그사건의수사에관여하거나압수·수색영장의집행에참여한검사가다시수사에관여|범죄의피해자인검사가그사건의수사에관여|압수·수색영장의집행에참여한검사가다시수사에관여)"
FORMAL_TRIAL = "약식명령에대한정식재판절차에서"
DOCKET = "(?:서면인)?공소장"
COACCUSED = "공동피고인중(?:의)?1인이다른공동피고인들과공동하여범행을하였다고자백한경우"
DEFENCE_REQUIRED = "필요적변호사건(?:에해당하는사건)?에서제1심의(?:증거조사와피고인신문등)?공판절차가변호인없이이루어졌다면"
REMAND = "피고인만의상고에의하여(?:상고심에서)?원심판결을파기하고사건을항소심에환송한경우"
PROCEEDINGS = (
    Rule(
        "prosecutor_participation",
        (
            ("p171215.1", "이유만으로 바로 그 수사가 위법하다거나"),
            ("p171215.1", "임의성이 없다고 볼 수는 없다"),
        ),
        INVOLVEMENT + "하였다면그자체로서",
        "수사가위법하다고볼수없다",
        "수사는위법하고그에따른참고인이나피의자의진술은임의성이인정되지않는다|수사가위법하다",
    ),
    Rule(
        "retrial_object",
        (("p168798.1", "효력을 잃은 약식명령이 아니라 유죄의 확정판결을 대상으로"),),
        FORMAL_TRIAL
        + "(?:유죄판결을확정받은자가재심을청구할경우|유죄판결이확정된경우)재심청구의대상은",
        "(?:약식명령이아니라)?유죄의확정판결이다",
        "(?:유죄의확정판결이아니라)?약식명령이다",
    ),
    Rule(
        "judge_disqualification",
        (
            ("p100410.1", "정식재판 절차의 항소심판결에 관여함은"),
            ("p100410.1", "제척, 기피의 원인"),
        ),
        "약식명령을발부한법관이그정식재판절차의항소심판결에관여한경우(?:이는)?제척사유(?:인‘법관이사건에관하여전심재판또는그기초되는조사심리에관여한때’)?에해당",
        "한다",
        "하지않는다",
    ),
    Rule(
        "record_misprint",
        (("p113061.1", "그 올바른 내용에 따라 증명력을 가진다"),),
        "공판조서의기재가(?:소송기록상)?명백한오기인경우(?:에는)?공판조서는(?:그)?올바른내용에따라증명력을",
        "가진다",
        "가지지않는다",
    ),
    Rule(
        "electronic_schedule",
        (
            ("p184374.1", "저장매체에 저장된 전자문서 부분을 제외하고"),
            ("p184374.1", "검사가 특정하지 않는다면 그 부분에 대해서는 공소를 기각"),
        ),
        "검사가"
        + DOCKET
        + "에전자문서나저장매체를첨부하는방식으로공소를제기한경우"
        + DOCKET
        + "에기재된부분만으로는공소사실이특정되지않고검사가법원의특정요구에응하지않으면그부분에대하여",
        "공소기각(?:의)?판결",
        "무죄판결|면소판결",
        "을선고해야한다",
    ),
    Rule(
        "dismissal_appeal",
        (
            ("p85685.2", "피고인에게 상소권이 인정되지 않으므로"),
            ("p85685.2", "법률상의 방식에 위반한 것이 명백한 때"),
        ),
        "피고인이공소를기각한제1심판결에대하여무죄를주장하며항소한경우(?:공소기각판결에대하여피고인에게상소권이인정되지않으므로)?이항소는법률상의방식에위반한것이명백한때에해당",
        "한다",
        "하지않는다",
    ),
    Rule(
        "severable_confession",
        (
            ("p112970.1", "자백한 피고인 자신의 범행에 관한 부분만을 취신하고"),
            ("p112970.1", "다른 공동피고인들이 범행에 관여하였다는 부분을 배척할 수 있다"),
        ),
        COACCUSED
        + "(?:반드시그자백을전부믿어공동피고인들전부에대하여유죄를인정하거나그전부를배척해야하는것은아니고)?(?:자유심증주의의원칙상)?법원(?:으로서는|은)자백한피고인자신의범행에관한부분만을취신하고다른공동피고인들이범행에관여하였다는부분을배척",
        *CAN,
    ),
    Rule(
        "provisional_return",
        (("p185886.1", "가환부를 거부할 수 있는 특별한 사정이 없는 한 가환부에 응하여야 한다"),),
        "검사는증거에사용할압수물에대하여가환부의청구가있는경우(?:가환부를거부할수있는)?특별한사정이없는한가환부에응",
        "해야한다",
        "할의무가없다|하지않아도된다",
    ),
    Rule(
        "defence_on_appeal",
        (
            ("p81959.1", "변호인 있는 상태에서 소송행위를 새로이 한 후"),
            ("p81959.1", "심리결과에 기하여 다시 판결하여야 한다"),
        ),
        DEFENCE_REQUIRED
        + "항소심으로서는변호인이?있는상태에서소송행위를새로이한후위법한제1심판결을파기하고항소심에서의(?:증거조사및진술|진술및증거조사)등심리결과에기하여다시판결",
        *MUST,
    ),
    Rule(
        "sentence_after_remand",
        (
            ("p124140.1", "그 파기된 항소심판결보다 중한 형을 선고할 수 없다"),
            ("p216685.2", "환송 전 원심판결과의 관계에서도 적용"),
        ),
        REMAND + "(?:에는)?(?:그)?파기된항소심판결보다중한형을선고",
        *CAN[::-1],
    ),
)

# Full predicate families for evidence and sentencing. Neither the words
# between quotation marks nor an isolated mention of a server, an appeal
# or a conviction is by itself evidence.
REMOTE = "원격지서버(?:에)?저장(?:된)?전자정보"
LOCAL = "컴퓨터등정보처리장치(?:에)?저장(?:된)?전자정보"
SOUND = "(?:‘[가-힣]{1,6}’소리는사람의목소리가아니라)?사물에서발생하는음향"
CRY = "(?:사람의목소리인‘[가-힣]{1,6}’소리도)?단순한비명소리"
CONVERSATION = "(?:통신비밀보호법에서말하는)?(?:‘타인간의대화’|타인간의대화)에해당"
TAPE = "녹음테이프(?:에수록된|의)대화내용이"
SENTENCE = "불이익변경금지(?:의)?원칙"
JUVENILE = "피고인이제1심판결선고시소년에해당하여부정기형을선고받았고"
ADULT = "피고인만이항소한항소심에서피고인이성년에이르러"
DOES_NOT_FOLLOW = ("한다고볼수없다|하지않는다", "한다고볼수있다|한다")

MEDIA = (
    Rule(
        "remote_storage",
        (
            ("p223349.1", "원격지 서버 저장 전자정보가 특정되어 있어야 한다"),
            ("p223349.1", "원격지 서버 저장 전자정보를 압수할 수는 없다"),
        ),
        "압수·수색영장에(?:기재된‘압수할물건’에)?(?:별도로"
        + REMOTE
        + "가특정되어있지않은채)?"
        + LOCAL
        + "만기재되어있(?:더라도|는경우)(?:컴퓨터등정보처리장치를이용하여)?"
        + REMOTE
        + "를압수",
        *CAN[::-1],
    ),
    Rule(
        "nonverbal_sound",
        (
            ("p184525.1", "사물에서 발생하는 음향은 타인 간의 ‘대화’에 해당하지 않는다"),
            ("p184525.1", "타인과 의사소통을 하기 위한 것이 아니라면 특별한 사정이 없는 한"),
        ),
        "(?:"
        + SOUND
        + "이고"
        + CRY
        + "에지나지않아|"
        + SOUND
        + "은|의사소통을위한것이아닌"
        + CRY
        + "는)특별한사정이없는한"
        + CONVERSATION,
        *DOES_NOT_FOLLOW,
    ),
    Rule(
        "recording_original",
        (
            ("p175311.2", "녹취록의 기재와 일치한다거나"),
            (
                "p175311.2",
                "중단되었다고 볼 만한 사정이 없다는 점만으로는 위와 같은 증명이 있다고 할 수 없다",
            ),
        ),
        "(?:"
        + TAPE
        + "(?:이를풀어쓴)?녹취록의기재와일치하거나(?:혹은)?)?"
        + TAPE
        + "중단되었다고볼만한사정이없다는점만으로는(?:그)?녹음테이프가원본이라는점이증명된것으로볼수",
        "없다",
        "있다",
    ),
    Rule(
        "completed_consent",
        (
            ("p145250.2", "증거동의가 간주된 후 증거조사를 완료한 이상"),
            ("p145250.2", "적법하게 부여된 증거능력이 상실되는 것이 아니다"),
        ),
        "정식재판절차의제1심에서2회불(?:출석|출정)을이유로증거동의로간주되었다면항소심에서공소사실을부인하면서간주된증거동의를(?:철회또는취소|취소또는철회)한다는의사표시를하더라도제1심에서부여된증거의증거능력은",
        "유지된다|상실되지않는다",
        "유지되지않는다|상실된다",
    ),
)
SENTENCING = (
    Rule(
        "partial_acquittal",
        (
            ("p216685.1", "피고인만이 상소한 사건에서"),
            (
                "p216685.1",
                "원심법원과 동일한 형을 선고하였다고 하여 그것이 불이익변경금지 원칙을 위반하였다고 볼 수 없다",
            ),
        ),
        "피고인만이상소한사건에서상소심이(?:원심법원이인정한)?범죄사실의일부를무죄로인정하면서도(?:피고인에대하여)?원심법원과동일한형을선고하였다고하여(?:그것이)?"
        + SENTENCE
        + "을위반하였다고볼수",
        "없다",
        "있다",
    ),
    Rule(
        "sentence_midpoint",
        (
            ("p214251.2", "피고인만이 항소하였는데"),
            ("p214251.2", "불이익변경금지 원칙 위반 여부를 판단하는 기준은"),
            ("p214251.2", "단기인 7년의 중간형"),
        ),
        JUVENILE
        + ADULT
        + "(?:항소심이)?제1심의부정기형을정기형으로변경해야할경우"
        + SENTENCE
        + "위반여부를판단하는기준은부정기형의",
        "장기와단기의중간형|장기와단기의평균",
        "장기|단기",
        "이다",
    ),
    Rule(
        "invalid_from_outset",
        (
            ("p169492.1", "헌법에 위배되어 효력이 없는 법령"),
            ("p169492.1", "무죄사유에 해당하는 것이지"),
            provision("325.0", "판결로써 무죄를 선고하여야 한다"),
        ),
        "형벌법령이재심판결당시폐지되었더라도그폐지가당초부터헌법에위배되어효력이없는법령에대한것인경우",
        "(?:면소판결이아닌)?무죄판결",
        "(?:무죄판결이아닌)?면소판결",
        "을(?:선고)?해야한다",
    ),
)

# Compound claims with prerequisites stated independently of the outcome.
CUSTODY = (
    Rule(
        "duty_on_duty",
        (provision("234.1", "누구든지"), provision("234.2", "그 직무를 행함에 있어")),
        "공무원은직무집행과무관하게우연히알게된범죄에대하여도고발의무가",
        "없다",
        "있다|있고이경우대리인으로하여금고발하게할수도있다",
    ),
    Rule(
        "repeated_arrest_request",
        (provision("200-2.4", "다시 체포영장을 청구하는 취지 및 이유"),),
        "(?:영장에의하여체포된피의자에대하여)?검사가(?:사법경찰관의신청에따라)?구속영장을청구하였으나기각된경우(?:피의자를즉시석방해야하고)?동일한범죄사실로다시체포영장을(?:사법경찰관이신청할수없고)?검사가청구",
        "하는것이항상금지되지는않는다",
        "할수도?없다",
    ),
    Rule(
        "custody_hearing_counsel",
        (provision("201-2.2", "구인한 후 심문"), provision("201-2.8", "직권으로 변호인을 선정")),
        "체포되지(?:않은|아니한)피의자에대하여구속영장이청구된경우(?:관할)?지방법원판사는(?:구인영장|구인을위한구속영장)을발부하여구인한후피의자를심문해야하고심문할피의자에게변호인이없으면직권으로변호인을선정",
        *MUST,
    ),
    Rule(
        "attendance_departure",
        (
            provision("276.0", "특별한 규정이 없으면 개정하지 못한다"),
            provision("281.1", "허가없이 퇴정하지 못한다"),
            provision("297.1", "퇴정하게 하고"),
        ),
        "피고인이공판기일에출석하지(?:않은|아니한)때에는특별한규정이없으면개정하지못하지만출석한피고인은재판장의허가없이퇴정하지못하고재판장은일정한사유가있으면피고인을퇴정하게",
        *CAN,
    ),
    Rule(
        "absent_sentencing",
        (
            provision("365.1", "다시 기일"),
            provision("365.2", "피고인의 진술없이 판결"),
            provision("277.0", "피고인만이 정식재판의 청구를 하여 판결"),
        ),
        "(?:항소심에서피고인이정당한사유없이(?:2회|두번)연속불출석한경우나)?약식명령에피고인만정식재판을청구한경우에피고인의출석없이판결을선고",
        *CAN,
    ),
    Rule(
        "process_powers",
        (
            provision("68.0", "피고인을 소환"),
            provision("79.0", "출석 또는 동행"),
            provision("73.0", "구인 또는 구금함에는 구속영장"),
            provision("70.1", "피고인을 구속할 수 있다"),
        ),
        "(?:수소(?:\\(受訴\\))?)?법원은피고인을소환하거나출석·동행을명할수도있고구속영장을발부하여구인또는구금",
        "할수(?:도)?있다",
        "할수없다",
    ),
    Rule(
        "executing_order_notice",
        (
            provision("85.1", "그 사본을 교부"),
            provision("85.3", "급속을 요하는 때"),
            provision("85.4", "신속히 구속영장을 제시"),
            provision("88.0", "즉시 공소사실의 요지와 변호인을 선임"),
        ),
        "구속영장을집행함에는피고인에게반드시영장을제시함은물론사본을교부해야하고즉시공소사실의요지에더하여변호인을선임할수있음까지고지",
        *MUST,
    ),
    Rule(
        "custodian_disposal",
        (
            provision("486.1", "관보에 공고"),
            provision("486.2", "국고에 귀속"),
            provision("486.3", "보관하기 어려운 물건은 공매"),
        ),
        "압수물환부대상자의소재가불명하거나기타사유로환부를할수없는경우관보공고후3(?:개월|월)이내에환부의청구가없는때에는국고에귀속하며보관이어렵거나가치가없으면모두폐기",
        *CAN[::-1],
    ),
)

RULES = (
    TRIAL
    + DISCLOSURE
    + HEARING
    + ORIGINAL
    + DIGITAL
    + PROCEEDINGS
    + MEDIA
    + SENTENCING
    + CUSTODY
    + tuple(Rule(*fields) for fields in HOLDINGS + PROCEDURE)
)


class Review:
    def __init__(self, bank, index, rules=RULES, *, supplement=None):
        if bank.year != index.year:
            raise ValueError("different source years")
        self.bank, self.index = bank, index
        self.rules = [(r, r.pattern()) for r in rules]
        self.specs = catalog()
        if supplement is not None:
            extra = supplement_catalog()
            if extra.keys() != supplement.keys() or extra.keys() & self.specs.keys():
                raise ValueError("invalid supplement membership")
            for key, doc in supplement.items():
                verify(doc, extra)
                if key != doc["id"]:
                    raise ValueError("wrong supplement key")
            self.specs = {**self.specs, **extra}
            # Only this layer sees additional holdings and change references.
            self.index = PrecedentIndex({**index.docs, **supplement}, bank.year)
        self.laws = manifest()
        self.checked = set()

    def resolve(self, key, anchor):
        if key.startswith("law."):
            u = resolve_provision(TEXTS, key, self.bank.year)
            return u if u and anchor and anchor == u.text else None
        if key.startswith("quote."):
            u = resolve_excerpt(QUOTES, key, self.bank.year, self.index.changed)
            return u if u and anchor and anchor == u.text else None
        if key.startswith("cpa."):
            u = self.bank.units.get(key)
            if not u:
                return None
            doc = self.bank.edition
            if not doc or doc["id"] != u.source or doc["rows"][key]["text"] != u.text:
                raise ValueError("unexpected edition")
            if not usable(self.bank, u):
                # For years strictly between snapshots, require the complete
                # paragraph to be identical on both sides. No future text is
                # used as the premise and changed rows remain blocked.
                later = self.bank.next_edition
                row = doc["rows"][key]
                if (
                    not later
                    or u.status != "edition_review"
                    or int(u.day[:4]) >= self.bank.year
                    or row.get("caution")
                    or later["rows"].get(key) != row
                    or compare_registry(key, row) not in {"duplicate", "new"}
                ):
                    return None
                if later["id"] not in self.checked:
                    verify_law(later, self.laws)
                    self.checked.add(later["id"])
            if u.source not in self.checked:
                verify_law(doc, self.laws)
                self.checked.add(u.source)
        else:
            u = self.index.bank.units.get(key)
            if not u or u.status != "precedent_review" or self.index.changed.get(u.ref):
                return None
            doc = self.index.docs[u.source]
            verify(doc, self.specs)
            row = self.index.row(u)
            if (u.ref, u.title, u.text, u.day) != (
                doc["docket"],
                row["title"],
                row["text"],
                doc["day"],
            ):
                raise ValueError("unexpected case")
            if (
                row.get("unpaired_group")
                or row["rule"]["separate_opinion"]
                or self.index.reason(u) == "conflict"
            ):
                return None
        if not anchor or anchor not in u.text:
            return None
        return u

    def review(self, text, frame, hits, *, passage="", detail=False, statement_stem=""):
        if hits or passage.strip() or frame.get("hold") != "no_rule" or frame.get("comparisons"):
            return hits
        if (
            frame.get("application", {}).get("reason") not in {"no_scope", "slot_review"}
            or frame.get("case_llm", {}).get("reason")
            in {"conflict", "change_review", "date_review", "scope_review", "alignment_conflict"}
            or frame["authority"]["reason"]
            in {"conflict", "ambiguous", "protected_hold", "context_review"}
            or frame["alignment"]["reason"] not in {"partial", "unresolved", "no_evidence"}
            or not self.bank.year
            or not 2013 <= self.bank.year <= 2026
            or len(text) > 1600
        ):
            return hits
        claim = compact(text)
        steps = []
        audit = frame["reviewed"] = dict(
            version=VERSION, reason="no_scope", proofs=[], review_required=True
        )
        if statement_stem and asks_unavailability(statement_stem):
            if not claim.endswith("경우"):
                return hits
            audit["condition"] = UNAVAILABLE
            claim += PREDICATE
        for rule, pattern in self.rules:
            if not (m := pattern.fullmatch(claim)):
                continue
            refs = {}
            anchors = []
            for k, anchor in rule.sources:
                u = self.resolve(k, anchor)
                if u is None:
                    audit.update(reason="source_review", blocked=k)
                    return hits
                refs[k] = u
                start = u.text.index(anchor)
                a = dict(id=k, start=start, end=start + len(anchor), digest=fingerprint(anchor))
                if detail:
                    a.update(text=anchor)
                anchors.append(a)
            if not refs:
                audit.update(reason="source_review")
                return hits
            tag = "expected" if m["expected"] is not None else "opposite"
            verdict = YES if tag == "expected" else NO
            first, *others = refs.values()
            proof = Proof(rule.name, rule.expected, m[tag], verdict, m["scope"])
            steps.append(step(first, claim, proof, others))
            audit["proofs"].append(
                dict(rule=rule.name, anchors=anchors, verdict=verdict, effect=list(m.span(tag)))
            )
        if not steps:
            return hits
        if len({s["verdict"] for s in steps}) != 1:
            audit["reason"] = "conflict"
            return hits
        if detail:
            audit["normalized_claim"] = claim
        decision = dict(
            version=VERSION,
            relation=steps[0]["verdict"],
            steps=steps,
            reason="verified",
            review_required=True,
        )
        frame["diagnosis"]["rules"] = [s["basis"] for s in steps]
        hits = bind(frame, hits, decision)
        audit["reason"] = decision["reason"]
        return hits
