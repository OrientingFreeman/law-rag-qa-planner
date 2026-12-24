"""Issue suggestions for untrusted exam propositions, never verified facts."""

import re

from . import confession as rules
from .evidence_choices import audit_topic, compare_labels

ISSUES = {
    "continuation": (
        ("309", rules.CONTINUATION),
        "앞선 강압에 따른 심리상태가 다음 진술에도 계속됐는가?",
        r"심리상태|가혹행위|다시자백",
    ),
    "burden": (
        ("309", "317", rules.BURDEN),
        "검사가 임의성에 관한 의문을 해소했는가?",
        r"증명책임|거증책임|의문점|검사가.{0,10}증명",
    ),
    "proof": (
        ("309", "317", rules.PROOF),
        "진술 경위·조서 형식 등 판단 자료와 증명 방법을 구분했는가?",
        r"자유로운(?:심증|증명)|엄격한증명|조서의형식",
    ),
    "promise": (
        ("309", rules.PROMISE),
        "강요나 위계, 이익과 교환하는 조건이 있었는가?",
        r"약속|교환조건|기망",
    ),
    "causation": (
        ("309", rules.CAUSATION),
        "의심 사유와 자백 사이의 인과관계가 없음이 명백한가?",
        r"인과관계",
    ),
    "degree": (
        ("310", rules.DEGREE),
        "자백의 진실성을 담보하는 정도와 범죄사실 전체의 증명을 구분했는가?",
        r"가공적|중요부분|진실한것|일일이",
    ),
    "indirect": (
        ("310", rules.DEGREE),
        "간접사실이나 정황도 자백을 뒷받침하는가?",
        r"간접증거|정황증거",
    ),
    "retelling": (
        ("310", rules.COUNTS),
        "타인이 피고인의 자백을 단순히 전한 것인가?",
        r"(?:자인|자백).{0,12}들었|자백을내용으로|자백을전해",
    ),
    "accomplice": (
        ("310", rules.ACCOMPLICE),
        "공범 관계가 있고 다른 피고인에 대해 쓰는 진술인가?",
        r"공범|공동피고인|상피고인",
    ),
    "ledger": (
        ("310", rules.LEDGER),
        "업무 과정에서 계속 기록한 자료인지 사후 자백인지 확인했는가?",
        r"수첩|장부|항해일지|기계적으로기재",
    ),
    "counts": (
        ("310", rules.COUNTS),
        "경합범의 각 범죄사실에 연결되는 자료를 구별했는가?",
        r"경합범|각범죄사실|각죄에",
    ),
    "observation": (
        ("310", rules.OBSERVATION),
        "직접 목격한 내용과 조서 자체의 증거능력을 확인했는가?",
        r"압수경위|직접목격",
    ),
    "registration": (
        ("310", rules.REGISTRATION),
        "등록 자료가 해당 사건에서 뒷받침하는 사실은 무엇인가?",
        r"자동차등록증|차량등록",
    ),
    "relevance": (
        ("310", rules.DEGREE),
        "자료가 주변 사정 외에 해당 자백의 진실성을 뒷받침하는가?",
        r"범행동기|보복|현장사진|수사보고서|제출의증거내용",
    ),
}


def suggest(text, stem=""):
    body = re.sub(r"\s+", "", text)
    issues = [key for key, (_, _, pattern) in ISSUES.items() if re.search(pattern, body)]
    refs = dict.fromkeys(ref for key in issues for ref in ISSUES[key][0])
    cautions = []
    if re.search("압수|수색|진술거부권|변호인참여", body):
        cautions.append("수집 절차의 적법성을 따로 확인한다.")
    if not issues:
        cautions.append("쟁점 미분류. 선지와 지문을 함께 검토한다.")
    return dict(
        issues=issues,
        questions=[ISSUES[k][1] for k in issues],
        reference_candidates=list(refs),
        cautions=cautions,
        review_required=True,
    )


def audit(questions, concepts):
    return audit_topic(questions, concepts, topic="confession", suggest=suggest, checked=rules.CHECKED)


def compare_pilot(report, pilot):
    return compare_labels(report, pilot, ISSUES)
