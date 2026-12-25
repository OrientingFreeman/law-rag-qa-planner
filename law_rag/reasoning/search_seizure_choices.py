"""Issue suggestions only, isolated from fact review and answer keys."""

import re

from . import search_seizure as rules
from .evidence_choices import audit_topic, compare_labels

ISSUES = {
    "disposal": (
        ("130", "131", "132", "135", "219"),
        "압수물 보관·폐기와 매각 후 대가보관의 요건 및 절차를 구별했는가?",
        r"압수물.{0,55}(?:폐기|매각|대가보관|보관하기)|압수물의보관",
    ),
    "return": (
        ("133", "134", "135", "218-2", "219", "94모51"),
        "처분 주체와 청구권자, 계속 압수 필요성, 장물과 포기 의사의 효과는 어떠한가?",
        r"(?<!가)환부(?:를|할|하여|하[는여]|청구|받|의무)|압수장물",
    ),
    "temporary": (
        ("133", "135", "218-2", "219"),
        "일반 가환부와 원형 보존 후 신속한 가환부, 수사 중 청구를 구분했는가?",
        r"가환부",
    ),
    "presentation": (
        ("118", "219"),
        "각 피처분자별 제시와 사본 교부의 요건·예외, 영장의 종류를 확인했는가?",
        r"영장.{0,12}제시|영장사본|사본.{0,3}교부",
    ),
    "inventory": (
        ("129", "219", rules.SELECTED),
        "압수한 파일 등 목록의 구체성, 교부 상대방과 시점은 어떠한가?",
        r"압수물?목록|상세목록",
    ),
    "premises": (
        ("123", "219"),
        "책임자나 주거주 등의 참여와 피의자·변호인에 대한 통지를 구별했는가?",
        r"주거주|이웃|제123조|간수자",
    ),
    "night": (
        ("125", "126", "219"),
        "야간집행 허가 기재나 장소·시간에 따른 예외가 있는가?",
        r"야간|일몰|일출",
    ),
    "warrant": (
        ("215",),
        "적용 시점의 신청·청구 주체, 혐의 정황과 필요성이 확인되는가?",
        r"범죄수사에필요|의심할만한정황|영장청구권",
    ),
    "link": (
        ("215", rules.RELATED),
        "혐의와의 객관적 관련성 및 대상자와의 인적 관련성을 구분했는가?",
        r"(?:객관|인)적관련성|혐의사실.{0,12}관련성|혐의사실.{0,12}무관|기본적사실관계|직접적으로연관",
    ),
    "selection": (
        ("106", rules.DIGITAL),
        "정보를 선별했는가? 전체 복제나 원본 반출이 필요했는가?",
        r"정보저장매체|전자정보|이미지파일|파일.{0,6}복제|포렌식",
    ),
    "participation": (
        ("121", "122", rules.DIGITAL, rules.SELECTED),
        "집행의 어느 단계인가? 선별 압수가 이미 종료된 파일 분석인가?",
        r"참여권|참여의?기회|참여.{0,6}보장|집행의일시",
    ),
    "unrelated": (
        (rules.DIGITAL,),
        "별건 발견 후 탐색을 멈추고 별도 영장과 참여 절차를 거쳤는가?",
        r"별건|별도(?:의)?범죄|우연히발견|다른범죄혐의",
    ),
    "voluntary": (
        ("218",),
        "제출 권한과 임의성, 제출자가 허용한 범위를 확인했는가?",
        r"임의(?:로)?제출|제출.{0,8}임의성|소지자.{0,15}제출|(?:로부터|에게서).{0,40}제출받",
    ),
    "abandoned": (
        ("218", rules.ABANDONED),
        "단순 분실인지 권리 포기나 그 객관적 외관이 있는지 구분했는가?",
        r"유류(?:물|한|된|하)|매체.{0,25}권리.{0,4}포기",
    ),
    "crime_scene": (
        ("216", rules.RETURN),
        "범행 중·직후의 장소와 긴급성, 지체 없는 사후영장과 기각 시 반환을 확인했는가?",
        r"범죄장소|범행직후|제216조제3항",
    ),
    "arrest_scene": (
        ("216",),
        "적법한 체포·구속과 그 현장의 시간적·장소적 범위에 해당하는가?",
        r"체포(?:현장|과정|범죄|.{0,6}현장|.구속하지)|제216조제1항제2호",
    ),
    "emergency": (
        ("217",),
        "긴급체포, 물건의 귀속, 긴급성과 체포 후 24시간 이내 처분을 확인했는가?",
        r"긴급체포|24시간|제217조제1항",
    ),
    "continued": (
        ("217",),
        "계속 압수 필요성, 지체 없는 신청, 체포 후 48시간 이내 검사 청구와 발부를 구분했는가?",
        r"계속압수|48시간|제217조제2항",
    ),
}


def suggest(text, stem=""):
    body = re.sub(r"\s+", "", text)
    issues = [key for key, (_, _, pattern) in ISSUES.items() if re.search(pattern, body)]
    refs = dict.fromkeys(ref for key in issues for ref in ISSUES[key][0])
    cautions = []
    if "abandoned" in issues:
        cautions.append(
            "유류물의 권리 포기 사실을 먼저 확인하고 일반적인 선별·참여 요건 적용을 유보한다."
        )
    if "voluntary" in issues:
        cautions.append(
            "현장에 있었다는 이유만으로 체포·범죄장소 압수의 사후영장 규정을 적용하지 않는다."
        )
        if "selection" in issues:
            refs.update(dict.fromkeys([rules.SUBMITTED, rules.CONTROL]))
    if not issues:
        cautions.append("미분류 선지의 쟁점과 적용 법령을 직접 확인한다.")
    return dict(
        issues=issues,
        questions=[ISSUES[k][1] for k in issues],
        reference_candidates=list(refs),
        cautions=cautions,
        review_required=True,
    )


def audit(questions, concepts):
    return audit_topic(questions, concepts, topic="search", suggest=suggest, checked=rules.CHECKED)


def compare_pilot(report, pilot):
    return compare_labels(report, pilot, ISSUES)
