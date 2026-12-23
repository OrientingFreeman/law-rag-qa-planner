"""Surface collection issues in exam options. No fact inference from asserted propositions."""

import re

from .evidence_choices import audit_topic, compare_labels
from .exclusion import BASE, BURDEN, CONSENT, GENERAL, LINK, ORDER, PRIVATE, WIRE

ISSUES = {
    "scope": (
        (BASE,),
        "명문 규정과 진술·비진술증거의 적용 범위는?",
        r"제308조의2|위법.{0,24}증거.{0,30}명문|명문.{0,15}위법수집|비진술증거",
    ),
    "exception": (
        (GENERAL, BURDEN),
        "실질적 침해와 예외를 뒷받침하는 검사의 증명을 확인했는가?",
        r"예외|실질적내용|특별한사정",
    ),
    "submission": (
        (BASE,),
        "제출 권한과 제출의 임의성은 확인됐는가?",
        r"임의(?:로)?제출|소유자.{0,6}소지자",
    ),
    "warrant": (
        (BASE, GENERAL),
        "영장 집행의 시점·범위·종료 및 별도 영장의 필요성은?",
        r"영장|별건|압수.{0,2}수색",
    ),
    "blood": (
        (BASE,),
        "신체 채취에 대한 동의, 영장과 사후 절차를 확인했는가?",
        r"채혈|혈액.{0,6}채취|감정처분허가장",
    ),
    "chronology": (
        (ORDER,),
        "채취와 압수 중 무엇이 먼저였는가?",
        r"지문채취|채취.{0,8}먼저|압수전.{0,6}채취",
    ),
    "derivative": (
        (LINK,),
        "원자료에 의존했는가? 후속 절차와 인과관계의 희석·단절을 확인했는가?",
        r"2차적?증거|이차적?증거|독수독과|인과관계|압수물을찍은사진|감정(?:의뢰)?회보",
    ),
    "private": (
        (PRIVATE,),
        "사인의 수집에 특별법이 적용되는가? 공익과 사적 이익은 어떻게 비교되는가?",
        r"사인이위법|사인에의한|사생활|인격적이익|절취|비밀보호조치",
    ),
    "recording": (
        WIRE,
        "대화에 해당하는가? 비공개 여부와 참여자, 녹음·청취 주체는?",
        r"타인간의대화|통신비밀보호법|녹음하|청취하|대화.{0,10}녹음",
    ),
    "consent": (
        (CONSENT,),
        "수집 당시의 동의와 증거 사용에 대한 동의를 구분했는가?",
        r"증거로.{0,7}동의|피고인(?:이나|또는)변호인.{0,3}동의",
    ),
}


def suggest(text, stem=""):
    body = re.sub(r"\s+", "", text)
    issues = [key for key, (_, _, pattern) in ISSUES.items() if re.search(pattern, body)]
    refs = dict.fromkeys(ref for k in issues for ref in ISSUES[k][0])
    cautions = []
    if "형사사법공조" in body:
        cautions.append("국외 수사와 형사사법공조의 근거를 별도 확인한다.")
    if re.search(r"강압|임의성.{0,6}의심", body):
        cautions.append("진술의 임의성을 별도 검토한다.")
    if not issues and not cautions:
        cautions.append("쟁점 미분류. 선지와 지문을 함께 검토한다.")
    return dict(
        issues=issues,
        questions=[ISSUES[k][1] for k in issues],
        reference_candidates=list(refs),
        cautions=cautions,
        review_required=True,
    )


def audit(questions, concepts):
    return audit_topic(questions, concepts, topic="illegal", suggest=suggest)


def compare_pilot(report, pilot):
    return compare_labels(report, pilot, ISSUES)
