"""Issue hints for Legal Choices. No statement in an option is trusted as fact."""

import re

from . import agreement as rules
from .evidence_choices import audit_topic, compare_labels

ISSUES = {
    "counsel": (
        (rules.CONSENT, rules.COUNSEL),
        "변호인에게 대리권이 있고 피고인의 명시적 반대·즉시 이의가 없는가?",
        r"변호인.{0,26}(?:대리|명시|동의)|피고인을대리",
    ),
    "duration": (
        (rules.WITHDRAW, rules.APPEAL),
        "조사 완료 전 철회인지, 이후의 번복이나 심급 변경인지 확인했는가?",
        r"철회|취소|갱신|심급|항소심|증거조사를마",
    ),
    "partial": (
        (rules.PART, rules.PERSON),
        "피고인별로 동의한 부분을 명확히 분리할 수 있는가?",
        r"가분적|일부에대한|공동피고인",
    ),
    "absence": (
        (rules.CONSENT, rules.ABSENCE),
        "출정 없는 조사가 허용되고 변호인·대리인도 불출석했는가?",
        r"퇴정|출석하지|출정하지|불출석",
    ),
    "simplified": (
        (rules.SIMPLE,),
        "간이공판절차 결정과 적용 조문, 당사자나 변호인의 이의를 확인했는가?",
        r"간이공판|제318조의3",
    ),
    "authenticity": (
        (rules.CONSENT,),
        "동의 외에 법원의 진정성 인정이 있는가?",
        r"진정한것|진정하다고",
    ),
    "waiver": (
        (rules.CONSENT,),
        "증거 사용에 대한 동의와 그 내용의 신빙성을 구분했는가?",
        r"반대신문권|전문증거금지",
    ),
    "implied": (
        (rules.CONSENT,),
        "맥락상 동의가 분명한가? 단순히 이견이 없다는 취지인가?",
        r"이견|묵시|별다른이의",
    ),
    "defense": (
        (rules.DEFENSE,),
        "유죄 입증을 위한 사용인가, 공소사실에 반하는 자료인가?",
        r"유죄증거에대한반대증거|공소사실과양립",
    ),
    "notice": (
        (rules.NOTICE,),
        "양쪽 진술의 해당 부분을 특정하고 반박 기회를 주었는가?",
        r"사전에|어느부분|공격방어",
    ),
    "hearing": (
        (rules.IMPEACH, rules.NOTICE),
        "법정에서 탄핵 취지를 밝히고 자료를 실질적으로 조사했는가?",
        r"증거조사|증거목록|입증취지",
    ),
    "use_limit": (
        (rules.LIMIT,),
        "범죄사실이나 간접사실의 인정에 이용하고 있는가?",
        r"간접사실|증명력을감[쇄소]|범죄사실을인정",
    ),
    "denied": (
        (rules.DENIAL, rules.IMPEACH),
        "내용 부인과 임의성 문제를 구분했는가?",
        r"내용을부인|임의로작성|피의자신문조서",
    ),
    "form": (
        (rules.DEFENSE, rules.IMPEACH),
        "형식적 진정성립 문제와 실제 사용 목적을 따로 확인했는가?",
        r"서명.{0,2}날인|성립의진정|진정성립",
    ),
    "reversal": (
        (rules.REVERSAL,),
        "증언을 마친 증인을 재소환하여 일방적으로 번복시켰는가?",
        r"증언.{0,22}번복|진술번복조서",
    ),
    "playback": (
        (rules.IMPEACH, rules.PLAYBACK),
        "수사기관의 진술 영상인지, 기억 환기를 위한 제한된 재생인지 확인했는가?",
        r"영상녹화물|기억.{0,3}환기",
    ),
}


def suggest(text, stem=""):
    body = re.sub(r"\s+", "", text)
    issues = [key for key, (_, _, pattern) in ISSUES.items() if re.search(pattern, body)]
    if "탄핵증거" not in body + stem and "증거동의" in stem and "hearing" in issues:
        issues.remove("hearing")
    refs = dict.fromkeys(ref for key in issues for ref in ISSUES[key][0])
    cautions = []
    if re.search("위법|임의성|임의로작성", body):
        cautions.append("수집 절차와 진술의 임의성을 별도로 확인한다.")
    if not issues:
        cautions.append("쟁점 미분류. 사용 목적과 선지를 직접 검토한다.")
    return dict(
        issues=issues,
        questions=[ISSUES[k][1] for k in issues],
        reference_candidates=list(refs),
        cautions=cautions,
        review_required=True,
    )


def audit(questions, concepts):
    return audit_topic(questions, concepts, topic="agreement", suggest=suggest, checked=rules.CHECKED)


def compare_pilot(report, pilot):
    return compare_labels(report, pilot, ISSUES)
