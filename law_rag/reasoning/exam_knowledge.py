"""Norms for explicit, closed-world comparisons. No text matching or exam keys here."""

from dataclasses import dataclass
import re

from . import agreement, appeal, confession, court, custody, hearsay, judgment
from . import principles, procedure, prosecution, special, trial

from .exam_semantic import RELATIONS
from .exam_cases import RULES
from .exam_articles import STATUTES
from .custody import _article

VERSION = "kr.criminal.exam.23"
SOURCES = (
    agreement.Review,
    appeal.Appeal,
    confession.Review,
    court.Court,
    custody.Procedure,
    hearsay.Screen,
    judgment.Judgment,
    principles.Principles,
    procedure.Process,
    prosecution.Procedure,
    special.Special,
    trial.Trial,
)


@dataclass(frozen=True)
class Norm:
    module: type
    refs: str
    actor: str
    condition: str
    effect: str
    expected: str
    since: int = 2011

    def __post_init__(self):
        if self.module not in SOURCES or not self.refs or not self.expected:
            raise ValueError("invalid norm")
        for ref in self.refs.split():
            if ref not in self.module.statutes and ref not in self.module.precedents:
                raise ValueError(f"unknown {self.module.knowledge_id} authority {ref}")


# Only conclusions for an expressly stated ground. Do not infer the ground from facts.
FORMS = {
    "menso": "면소판결",
    "dismissal_judgment": "공소기각판결",
    "dismissal_order": "공소기각결정",
}
GROUNDS = {
    "prior_final": "동일 사건 확정판결",
    "general_amnesty": "일반사면",
    "expiry": "공소시효 완성",
    "no_jurisdiction": "피고인에 대한 재판권 부재",
    "duplicate": "동일 사건 이중기소",
    "invalid_prosecution": "공소제기 절차의 법령 위반으로 무효",
    "complaint_withdrawn": "친고죄의 유효한 고소 취소",
    "charge_withdrawn": "공소 취소",
    "death_or_dissolution": "피고인 사망 또는 피고 법인 소멸",
    "competing_courts": "관할 경합으로 심판 불가",
}
NORMS = {
    "ruling."
    + key: Norm(
        judgment.Judgment, ref, "법원", GROUNDS[key], "재판 형식", FORMS[judgment.FORMS[ref]]
    )
    for ref, grounds in judgment.GROUNDS.items()
    for key in grounds
    if key in GROUNDS
}


def register(key, module, refs, actor, condition, effect, expected, since=2011):
    if key in NORMS:
        raise ValueError("duplicate norm " + key)
    NORMS[key] = Norm(module, refs, actor, condition, effect, expected, since)


for label, code in {
    "일반공판": "trial",
    "간이공판": "simplified_trial",
    "즉결심판": "immediate",
    "약식": "summary_order",
}.items():
    exception = code in confession.CORROBORATION_EXCEPTIONS
    register(
        label + ".자백보강",
        confession.Review,
        "310 immediate-10" if exception else "310",
        "법원",
        label + " 절차",
        "자백보강법칙",
        "배제" if exception else "적용",
    )
    register(
        label + ".자백배제",
        confession.Review,
        "309",
        "법원",
        label + " 절차",
        "자백배제법칙",
        "적용",
    )
# Some document rules alone are excluded in immediate trials. A general assertion
# about hearsay in this setting is insufficient for a document-specific conclusion.
register("일반공판.전문", hearsay.Screen, "310-2", "법원", "일반공판", "전문법칙 원칙", "적용")
register("간이공판.전문", agreement.Review, "318-3", "법원", "간이공판", "전문법칙 원칙", "배제")
register(
    "약식.전문", hearsay.Screen, "310-2", "법원", "약식명령의 서면심리", "전문법칙 원칙", "배제"
)
register(
    "jury.simplified", trial.Trial, "jury-43 286-2", "법원", "국민참여재판", "간이공판절차", "배제"
)
register(
    "presumed",
    principles.Principles,
    "275-2 constitution-27",
    "피고인",
    "유죄판결 확정 전",
    "추정",
    "무죄",
)
register(
    "record",
    principles.Principles,
    "courts-59",
    "누구든지",
    "재판장 허가 없는 법정 내 촬영 등",
    "촬영 등 허용",
    "불허",
)
register(
    "support",
    principles.Principles,
    "307",
    "법원",
    "범죄사실 인정",
    "증명 정도",
    "합리적 의심 배제",
)
register(
    "trial.order",
    trial.Trial,
    "283-2 284 285 286 290 296-2",
    "법원",
    "통상 절차의 원칙적 순서",
    "단계 순서",
    "진술거부권고지→인정신문→모두절차→증거조사→피고인신문",
)
register(
    "defense.open",
    trial.Trial,
    "282",
    "법원",
    "필요적 변호사건, 변호인 불출석",
    "원칙적 개정",
    "불허",
)
register(
    "defense.sentence",
    trial.Trial,
    "282",
    "법원",
    "필요적 변호사건, 변호인 불출석",
    "판결만 선고",
    "허용",
)
for ground, label in {
    "detained": "구속",
    "minor": "미성년",
    "senior": "70세 이상",
    "serious": "사형 또는 무기 또는 단기 3년 이상 징역",
}.items():
    if ground in trial.MANDATORY:
        register(
            "counsel." + ground,
            trial.Trial,
            "33",
            "법원",
            label + " 피고인에게 변호인이 없음",
            "직권 국선변호인 선정",
            "의무",
        )
register(
    "renew.judge",
    trial.Trial,
    "301",
    "법원",
    "개정 후 판사 교체, 판결 선고만 하는 경우 제외",
    "공판절차 갱신",
    "의무",
)
register(
    "renew.prosecutor",
    trial.Trial,
    "301",
    "법원",
    "개정 후 검사 교체만 있는 경우",
    "공판절차 갱신",
    "의무없음",
)
register(
    "prosecutor.absent",
    trial.Trial,
    "278",
    "법원",
    "검사에게 두 차례 이상 통지 후 불출석 또는 판결만 선고",
    "검사 없이 개정",
    "허용",
)
register(
    "late.proof",
    trial.Trial,
    "266-13",
    "법원",
    "공판준비기일에 미신청한 증거",
    "공판기일 직권 조사",
    "허용",
)
register(
    "list",
    trial.Trial,
    "266-3",
    "검사",
    "기소 사건의 서류·물건 목록",
    "피고인·변호인 열람·등사 거부",
    "불허",
)
register(
    "consent",
    agreement.Review,
    "318",
    "법원",
    "검사와 피고인이 동의하고 진정성이 인정된 서류 또는 물건",
    "증거 사용",
    "허용",
)
register(
    "serve",
    prosecution.Procedure,
    "266",
    "법원",
    "공소제기 후 피고인 또는 변호인에게 부본 송달",
    "최종 기한",
    "5일 전",
)
register(
    "notice",
    prosecution.Procedure,
    "258",
    "검사",
    "불기소 또는 타관송치",
    "피의자 통지 시점",
    "즉시",
)
register(
    "refile",
    prosecution.Procedure,
    "329",
    "검사",
    "공소취소에 따른 기각결정 확정",
    "재기소 요건",
    "취소 후 다른 중요 증거 발견 필요",
)
register(
    "petition.final",
    prosecution.Procedure,
    "262",
    "검사",
    "재정신청 기각 확정, 다른 중요 증거 발견 없음",
    "소추",
    "불허",
)
register(
    "petition.date",
    prosecution.Procedure,
    "262-4",
    "법원",
    "재정신청 인용 시 시효에 관한 기소 의제",
    "기준일",
    "결정일",
)
register(
    "charge.type",
    prosecution.Procedure,
    "254",
    "검사",
    "복수 범죄사실·적용법조의 예비적·택일적 기재",
    "기재",
    "허용",
)
register(
    "complaint",
    prosecution.Procedure,
    "232",
    "피해자",
    "반의사불벌죄 처벌희망 의사표시 철회",
    "고소취소 규정 준용",
    "적용",
)
register(
    "re_arrest",
    custody.Procedure,
    "200-4",
    "수사기관",
    "긴급체포 후 영장 미발부 석방, 같은 범죄사실",
    "재체포 시 영장 필요",
    "필요",
)
register(
    "time.start",
    judgment.Judgment,
    "253 " + judgment.CHANGE,
    "법원",
    "공소장 변경",
    "시효 완성 판단 기준시점",
    "당초 기소",
)
register(
    "time.penalty",
    judgment.Judgment,
    "249 " + judgment.CHANGE,
    "법원",
    "공소장 변경으로 법정형 차이",
    "시효기간 기준",
    "변경 후 법정형",
)
register(
    "time.max", judgment.Judgment, "250", "법원", "병과형 또는 선택형", "시효기간 기준", "중한 형"
)
register("time.filing", judgment.Judgment, "253", "검사", "공소 제기", "공소시효 진행", "정지")
register(
    "time.co",
    judgment.Judgment,
    "253",
    "검사",
    "공범 1인에 대한 공소제기",
    "다른 공범 시효정지 효력",
    "적용",
)
register(
    "venue.current",
    court.Court,
    "4 2011도12927",
    "법원",
    "기소 당시 피고인의 현재지",
    "토지관할",
    "인정",
)
register(
    "venue.ship",
    court.Court,
    "4",
    "법원",
    "국외 대한민국 선박 내 범죄",
    "선적지 또는 범죄 후 선착지 관할",
    "인정",
)
register("joinder", court.Court, "9", "법원", "관련 사건의 사물관할이 다름", "병합관할", "합의부")
register(
    "recusal.hold",
    court.Court,
    "22 2002도4893",
    "법원",
    "변론 종결 뒤 기피신청",
    "소송 진행 정지 없이 판결 선고",
    "허용",
)
register("appeal.reason", appeal.Appeal, "338 92모21", "검사", "재판 이유만 다툼", "상소", "불허")
register(
    "appeal.benefit", appeal.Appeal, "338 368", "검사", "피고인의 이익을 위한 상소", "제기", "허용"
)
register(
    "appeal.worse",
    appeal.Appeal,
    "368",
    "법원",
    "피고인만 또는 피고인의 이익을 위한 항소",
    "불이익변경금지",
    "적용",
)
register(
    "preservation.form", trial.Trial, "184", "청구권자", "증거보전 청구", "사유 소명 방식", "서면"
)
register(
    "preservation.methods",
    trial.Trial,
    "184",
    "청구권자",
    "제1회 공판기일 전, 미리 보전할 필요",
    "압수·수색·검증·증인신문 청구",
    "허용",
)
register(
    "summary.reject",
    special.Special,
    "455",
    "청구인",
    "약식명령 정식재판 청구 기각결정",
    "즉시항고",
    "허용",
)
register(
    "immediate.limit",
    special.Special,
    "immediate-2",
    "판사",
    "즉결심판의 벌금·구류·과료",
    "벌금 상한",
    str(special.IMMEDIATE_FINE_LIMIT) + "원 이하",
)
register(
    "retrial.novelty",
    special.Special,
    "420 2005모472",
    "법원",
    "재심의 새 증거의 명백성",
    "새 증거만 독립 평가",
    "불허",
)
register(
    "retrial.menso",
    special.Special,
    "420",
    "청구인",
    "면소판결 자체",
    "유죄 확정판결 대상 재심",
    "부적법",
)
register(
    "retrial.death",
    special.Special,
    "2014모739",
    "법원",
    "개시 여부 확정 전 재심청구인 사망",
    "청구절차 종료",
    "종료",
    2015,
)


class Additional:
    """Authorities used across multiple procedural screens."""

    knowledge_id = "kr.criminal.relations"
    statutes = {k: v for module in SOURCES for k, v in module.statutes.items()}
    precedents = {k: v for module in SOURCES for k, v in module.precedents.items()}
    precedents.update(
        {
            "89도612": "수사단계의 구속영장 발부와 전심 관여",
            "2011도15869": "공판조서 열람 침해와 판결에 미친 영향의 구별",
            "80도333": "간이공판에서 증거조사 방식",
            "2019도16259": "검사 간인이 누락된 공소장과 일체성",
            "2011도5459": "체포·구속인 접견부의 증거능력",
            "80도2570": "기소 후 진술조서의 증거능력",
            "2017도5977": "외국에서 무죄 확정된 미결구금",
            "2014도7976": "불심검문의 증표 제시",
            "83도712": "일정한 증거 발견 시 자백하기로 한 약속",
            "2013모2347": "재정신청 재항고장 도달과 재소자 특칙",
            "2019도13290": "압수경위란의 독립적 증거성",
            "2001도4283": "처벌불원 의사표시와 대리권 수여",
            "2008도4762": "공정거래위원회 고발과 고소불가분",
            "2013도1658": "합의부에서 단독 관할로의 변경",
            "92도1211": "원자료의 기계적 복사 부분",
            "83도3145": "일본 세관의 범칙물건감정서 등",
            "2003도5693": "구속적부심문조서의 증거능력",
            "87도1269": "간이공판의 자백과 명시적 유죄 자인",
            "2005도1247": "위법한 함정수사와 공소제기 효력",
            "99도4341": "체포 고지와 제압의 선후",
            "2019도15178": "임의제출의 증명책임",
            "2008도3300": "절도범과 장물범의 증인 지위",
            "86모46": "입원과 상소권 회복",
        }
    )


OTHER_LAWS = {
    "constitution": "대한민국헌법",
    "criminal": "형법",
    "check": "부정수표 단속법",
    "jury": "국민의 형사재판 참여에 관한 법률",
    "procedure-rule": "형사소송규칙",
    "compensation": "형사보상 및 명예회복에 관한 법률",
    "courts": "법원조직법",
    "juvenile": "소년법",
    "communications": "통신비밀보호법",
    "police": "경찰관 직무집행법",
    "prosecution-old": "검찰청법",
    "immediate": "즉결심판에 관한 절차법",
}
Additional.statutes["procedure-rule-106"] = (
    "형사소송규칙 제106조",
    "https://www.law.go.kr/법령/형사소송규칙/제106조",
)
SOURCES = (*SOURCES, Additional)
WINDOWS = {**RELATIONS, **RULES}
for fact in WINDOWS.values():
    for ref in fact.refs.split():
        if ref in Additional.statutes or ref in Additional.precedents:
            continue
        if ref.split("-")[0].isdigit():
            Additional.statutes[ref] = _article(ref)
        else:
            prefix, number = re.fullmatch(r"([a-z-]+)-(\d+(?:-\d+)?)", ref).groups()
            number = number.replace("-", "조의")
            statute = OTHER_LAWS[prefix]
            label = "제" + number + ("" if "조의" in number else "조")
            Additional.statutes[ref] = (
                f"{statute} {label}",
                f"https://www.law.go.kr/법령/{statute.replace(' ','')}/{label}",
            )
    owner = next(
        m for m in SOURCES if all(r in m.statutes or r in m.precedents for r in fact.refs.split())
    )
    register(
        fact.key,
        owner,
        fact.refs,
        fact.actor,
        fact.condition,
        fact.effect,
        "긍정" if fact.positive else "부정",
        fact.since,
    )


# Intermediate conclusions can feed other independent rules.
register(
    "venue.priority", Additional, "12", "법원", "동일사건 사물관할 경합", "심판 법원", "합의부"
)
register(
    "limit.pending",
    Additional,
    "249",
    "법원",
    "공소제기 후 판결 미확정",
    "시효 완성 간주 기간",
    "25년",
)
register(
    "search.scene", Additional, "216", "수사기관", "적법한 체포현장 압수", "별도 영장", "불필요"
)
register(
    "search.deadline",
    Additional,
    "217",
    "수사기관",
    "체포현장 압수물 계속 압수 시 지체 없이 청구",
    "영장 청구 최종 기한",
    "체포시부터48시간",
)
register(
    "review.clock",
    Additional,
    "procedure-rule-106",
    "법원",
    "체포 구속 적부심 심문 종료 후",
    "결정 기한",
    "24시간",
)
register(
    "review.serial",
    Additional,
    "214-2",
    "법원",
    "명백한 수사방해 목적의 순차 적부심 청구",
    "심문 없는 기각",
    "허용",
)
register(
    "review.indict", Additional, "214-2", "법원", "적부심 청구 후 공소제기", "적부심 결정", "의무"
)
register(
    "jury.evidence",
    Additional,
    "jury-44",
    "배심원·예비배심원",
    "국민참여재판",
    "증거능력 심리 관여",
    "불허",
)
register(
    "petition.notify",
    Additional,
    "262",
    "법원",
    "재정신청서 송부받은 날부터",
    "피의자 통지기한",
    "10일",
)
register(
    "petition.decide",
    Additional,
    "262",
    "법원",
    "재정신청서 송부받은 날부터",
    "재정신청 결정기한",
    "3개월",
)
register(
    "arrest.notify",
    Additional,
    "87 200-6 procedure-rule-51",
    "수사기관",
    "긴급체포한 피의자에게 변호인이 있음",
    "변호인 서면 통지 최종기한",
    "24시간",
)
register("quasi.old", Additional, "416", "청구인", "재판 고지 후 구법상 준항고", "청구기한", "3일")
register(
    "quasi.current", Additional, "416", "청구인", "재판 고지 후 준항고", "청구기한", "7일", 2020
)


for key, provision in STATUTES.items():
    Additional.statutes.setdefault(provision.article, _article(provision.article))
    register(
        key,
        Additional,
        provision.article,
        provision.actor or "생략",
        provision.condition or "별도 조건 없음",
        provision.action,
        provision.mode,
        provision.since,
    )


for number in ("340", "341", "214-2", "94"):
    Additional.statutes.setdefault(number, _article(number))
register(
    "standing.bail",
    Additional,
    "94 214-2",
    "보석청구권자",
    "통상의 보석 청구",
    "구속된 대상의 지위",
    "피고인",
    2013,
)
register(
    "standing.guardian",
    Additional,
    "340 341",
    "피고인의 법정대리인",
    "피고인의 명시적 반대에도 피고인을 위하여",
    "상소",
    "허용",
    2013,
)


def last_year(key):
    if key == "quasi.old":
        return 2019
    return WINDOWS[key].until if key in WINDOWS else 2026


def compare(key, claim, year):
    norm = NORMS[key]
    refs = norm.refs.split()
    until = last_year(key)
    held = norm.since > 2011 or until < 2026 if year is None else not norm.since <= year <= until
    return dict(
        topic=key,
        actor=norm.actor,
        condition=norm.condition,
        effect=norm.effect,
        claim=claim,
        expected=norm.expected,
        references=refs,
        module=norm.module.knowledge_id,
        since=norm.since,
        until=until,
        date_hold=held,
        matched=None if held else claim == norm.expected,
    )


def catalog(reference=None):
    """Resolve identifiers against each owning module, without copying the authority map."""
    rows = []
    for key, norm in sorted(NORMS.items()):
        refs = norm.refs.split()
        if reference and reference not in refs:
            continue
        source = norm.module
        authorities = {}
        for ref in refs:
            if ref in source.statutes:
                title, url = source.statutes[ref]
                authorities[ref] = dict(title=title, url=url)
            else:
                authorities[ref] = dict(title=source.precedents[ref])
        rows.append(
            dict(
                topic=key,
                module=source.knowledge_id,
                actor=norm.actor,
                condition=norm.condition,
                effect=norm.effect,
                expected=norm.expected,
                since=norm.since,
                until=last_year(key),
                authorities=authorities,
            )
        )
    return dict(version=VERSION, review_required=True, count=len(rows), norms=rows)
