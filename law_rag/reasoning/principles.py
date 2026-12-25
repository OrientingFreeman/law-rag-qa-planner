"""Constitutional safeguards and proof review for a single material fact."""

from dataclasses import replace

from .custody import _article
from .evidence_review import EFFECTIVE
from .procedure import _share
from .prosecution import Procedure, _Facts

CHECKED = "2026-12-25"
ARTICLES = """130 131 132 133 134 135 163 218-2 219 237 240 244-3 246 275-2
283-2 294-3 295 297 307 308 308-2 310 325""".split()


def _law(name, number):
    title = f"{name} 제{number}조"
    return title, "https://www.law.go.kr/법령/" + title.replace(" ", "/")


class Principles(Procedure):
    knowledge_id = "kr.criminal.principles"
    title = "형사절차의 기본원칙과 증명 검토"
    statutes = {
        **{k: _article(k) for k in ARTICLES},
        **{f"constitution-{n}": _law("대한민국헌법", n) for n in (12, 13, 27, 28, 45, 109)},
        "courts-57": _law("법원조직법", 57),
        "courts-59": _law("법원조직법", 59),
        "filming-4": _law("법정방청및촬영등에관한규칙", 4),
        "juvenile-24": _law("소년법", 24),
        "criminal-52": _law("형법", 52),
    }
    precedents = {
        "94모51": "소유권이나 환부청구권 포기와 수사기관의 환부의무",
        "2003도3133": "자발적 신고와 조사 중 시인의 구별",
        "2012도8641": "범죄사실에 대한 검사의 증명책임과 유죄 인정의 증명 정도",
        "2010도14262": "간접증거의 종합평가와 합리적 의심",
    }


def _presumption(f):
    if f.flag("final", "해당 공소사실의 유죄판결이 확정되었는가?", "275-2", False):
        f.hold = "finality_review"
        f.notes.append("확정 범위와 다른 공소사실을 구별한다.")
        return
    f.flag(
        "no_prejudgment", "유죄를 전제로 형벌에 준하는 불이익을 주지 않았는가?", "constitution-27"
    )
    if f.flag("restriction", "미결수용·징계 등 별도 제한이 있는가?", "constitution-27", False):
        f.flag("basis", "제한의 독립된 법적 근거와 목적이 있는가?", "constitution-12")
        f.flag("proportionate", "개별 필요성과 침해의 정도를 검토했는가?", "constitution-27")


def _fairness(f):
    mode = f.choice(
        "issue",
        "speed structure due scope",
        "지연·소송구조·적법절차·적용범위 중 어느 쟁점인가?",
        "constitution-27",
    )
    if mode == "speed":
        f.flag(
            "delay_reviewed",
            "기간, 사건의 난이도, 지연 원인과 당사자의 불이익을 확인했는가?",
            "constitution-27",
        )
        f.notes.append("기간 경과 자체로 사건의 종결이나 면소를 도출하지 않는다.")
    elif mode == "structure":
        f.flag("separation", "소추권과 심판권의 분리 및 심판범위를 지켰는가?", "246")
        f.flag("initiative", "법원의 직권 개입에 구체적 근거가 있는가?", "295")
        f.notes.append("제295조는 증거결정에 한한다. 그 밖의 직권행위는 개별 근거를 확인한다.")
    elif mode == "scope":
        f.hold = "scope_review"
        f.notes.append(
            "재판권·인적 특권과 개정법 부칙의 경과규정, 이미 마친 행위의 효력을 별도로 대조한다."
        )
        return
    elif mode == "due":
        f.flag(
            "lawful_process",
            "기본권 제한의 법적 근거와 절차의 적정성이 확인되는가?",
            "constitution-12",
        )
    f.flag("defense", "실질적 방어 준비와 의견 진술의 기회를 보장했는가?", "constitution-27")


def _publicity(f):
    mode = f.choice(
        "mode",
        "hearing judgment victim filming juvenile removal",
        "심리·판결·특별한 공개 제한 중 어디에 해당하는가?",
        "constitution-109",
    )
    if mode == "hearing":
        if f.flag("open", "심리를 공개했는가?", "courts-57", False) is False:
            f.flag(
                "ground",
                "국가안전보장·안녕질서·선량한 풍속을 해칠 우려가 있는가?",
                "constitution-109",
            )
            f.flag("decision", "법원의 결정과 이유를 밝힌 선고가 있었는가?", "courts-57")
    elif mode == "judgment":
        f.flag("open", "판결 선고 자체는 공개했는가?", "constitution-109")
    elif mode == "victim":
        f.flag(
            "application", "피해자 증인신문에서 피해자·법정대리인 또는 검사가 신청했는가?", "294-3"
        )
        f.flag("protection", "사생활의 비밀 또는 신변보호를 위해 필요한가?", "294-3")
        f.flag("decision", "법원의 비공개 결정과 이유 고지가 있었는가?", "294-3")
    elif mode == "filming":
        f.flag("permission", "재판장 허가가 있는가?", "courts-59")
        if f.flag("consent", "피고인이 동의했는가?", "filming-4", False) is False:
            f.flag(
                "public_interest", "동의 없이 허가할 공공의 이익과 상당성이 있는가?", "filming-4"
            )
        f.notes.append("일반 촬영 허가 기준 외에 시점·중계 특례를 확인한다.")
    elif mode == "juvenile":
        f.flag(
            "closed",
            "소년보호사건 심리를 비공개로 하고 별도 참석 허가를 구분했는가?",
            "juvenile-24",
        )
    elif mode == "removal":
        f.flag("necessity", "면전 진술의 곤란에 따른 재판장의 퇴정 조치인가?", "297")
        f.flag("restored", "다시 입정시키고 진술 요지를 알렸는가?", "297")
        f.flag("cross", "실질적인 반대신문 기회가 있었는가?", "163")
        f.notes.append("특정인 퇴정은 일반 방청의 제한과 구분한다.")


def _silence(f):
    role = f.choice(
        "role",
        "suspect accused external",
        "피의자신문·피고인 공판·기타 진술 요구 중 어느 것인가?",
        "constitution-12",
    )
    if role == "external":
        f.flag(
            "testimonial", "신체적 자료 채취와 구별되는 진술 요구인가?", "constitution-12", False
        )
        f.flag("incriminating", "자신의 형사책임에 불리할 수 있는가?", "constitution-12", False)
        f.hold = "scope_review"
        f.notes.append(
            "형사절차 밖의 신고·증언은 강제 범위와 고지의무의 법적 근거를 별개로 확인한다."
        )
        return
    if role == "suspect":
        f.flag("suspect", "조사 당시 실질적으로 피의자였는가?", "244-3")
        for key, prompt in (
            ("no_disadvantage", "불이익 금지 고지"),
            ("use_warning", "증거 사용 가능성 고지"),
            ("assistance", "변호인 조력 고지"),
            ("rights_recorded", "권리 행사 의사 확인과 기록"),
        ):
            f.flag(key, prompt + "가 확인되는가?", "244-3")
    if role in {"suspect", "accused"}:
        f.flag(
            "silence",
            "신문 전 전부 또는 개별 진술을 거부할 권리를 고지했는가?",
            "244-3" if role == "suspect" else "283-2",
        )
    f.flag("no_inference", "단순 묵비를 불리한 추론의 근거에서 제외했는가?", "constitution-12")
    f.notes.append("묵비와 적극적인 증거조작 등 별개의 행위를 구별한다.")


def _surrender(f):
    target = f.choice(
        "recipient", "authority victim", "신고 상대방은 수사기관인가 피해자인가?", "criminal-52"
    )
    if target == "victim":
        f.flag("against_will", "피해자의 의사에 반하여 처벌할 수 없는 죄인가?", "criminal-52")
        f.flag("admission", "피해자에게 자복하였는가?", "criminal-52")
        f.findings["type"] = "victim_admission"
    elif target == "authority":
        f.refs.extend(["237", "240"])
        f.flag(
            "voluntary",
            "질문에 대한 답변이나 부인 뒤 단순 시인과 구별되는 자발적 신고인가?",
            "2003도3133",
        )
        f.flag("offense", "신고의 축소·부인 여부를 살펴 범죄 성립에 필요한 사실이 포함됐는지 확인했는가?", "2003도3133")
        f.flag("submission", "자신에 대한 처분을 수사기관에 맡겼는가?", "2003도3133")
    f.notes.append("형법상 일반 감면은 재량이다. 특별법과 자백의 증거능력·보강은 따로 검토한다.")


def _property(f):
    who = f.choice("authority", "court police prosecutor", "압수물 처분 주체는 누구인가?", "133")
    act = f.choice(
        "action",
        "preserve discard sale return temporary stolen",
        "보관·폐기·대가보관·환부 중 어떤 처분인가?",
        "130",
    )
    if who == "unknown" or act == "unknown":
        return
    if who == "prosecutor" and act not in {"return", "temporary"}:
        f.hold = "authority_review"
        f.notes.append("검사의 해당 처분 근거와 경과규정을 별도로 확인한다.")
        return
    if who == "police":
        ref = "218-2" if act in {"return", "temporary"} else "219"
        f.flag("consulted", "검사의 의견을 들었는가?", ref)
        f.flag("followed", "의견을 따랐거나 따르지 않을 정당한 사유가 있는가?", ref)
    if act in {"sale", "stolen"} or (who == "court" and act in {"return", "temporary"}):
        f.flag("notice", "처분 주체별 준용 범위와 사전 통지 이행을 확인했는가?", "135")
    if act == "preserve":
        f.flag("protected", "상실·파손 방지 조치와 보관 방법이 적절한가?", "131")
    elif act == "discard":
        if f.flag("danger", "위험 발생 우려가 있는가?", "130", False) is False:
            f.flag("prohibited", "법령상 생산·제조·소지·소유·유통이 금지된 물건인가?", "130")
            f.flag("storage", "부패 우려 또는 보관 곤란이 있는가?", "130")
            f.flag("consent", "권리자 등의 동의가 있는가?", "130")
    elif act == "sale":
        if f.flag("confiscation", "몰수하여야 할 물건인가?", "132", False) is False:
            f.flag("unreachable", "환부 대상이지만 수령인 또는 소재를 알 수 없는가?", "132")
        f.flag("storage", "멸실·파손·부패·현저한 가치감소 우려나 보관 곤란이 있는가?", "132")
        f.flag("proceeds", "매각 대가를 보관하는가?", "132")
    elif act == "stolen":
        f.flag("clear", "장물로서 피해자에게 돌려줄 이유가 명백한가?", "134")
        f.notes.append("사건 종결 전 피해자 환부 가능성을 검토한다.")
    elif who != "court":
        f.flag("request", "소유자·소지자·보관자 또는 제출인의 청구가 있는가?", "218-2")
        f.flag("eligible", "계속 압수가 불필요한 물건 또는 증거에 사용할 물건인가?", "218-2")
        if f.flag("refused", "청구가 거부되었는가?", "218-2", False):
            f.hold = "court_request_review"
            f.notes.append("대응 법원에 대한 결정 청구와 환부·가환부 결정의 이행을 확인한다.")
        f.refs.append("94모51")
        f.notes.append("공소제기 전 청구도 검토한다. 포기 의사만으로 환부의무가 없어졌다고 보지 않는다.")
    elif act == "return":
        f.flag("unnecessary", "계속 압수가 불필요하여 종결 전에도 환부해야 하는가?", "133")
    else:
        f.flag("evidence", "증거에 공할 물건인가?", "133")
        ongoing = f.flag(
            "ongoing", "증거 전용으로 압수했고 소유자·소지자가 계속 사용해야 하는가?", "133", False
        )
        if ongoing:
            f.flag("prompt", "원형보존 조치를 하고 신속히 가환부하는가?", "133")
        elif ongoing is False:
            f.flag("request", "재량 가환부를 청구할 자의 청구가 있는가?", "133")


def _proof(f):
    fact = f.choice(
        "fact",
        "crime procedure sentencing confiscation",
        "범죄사실인지 절차·양형·몰수 관련 사실인지 구별했는가?",
        "307",
    )
    if fact == "crime":
        f.flag("strict", "증거능력 있는 증거를 적법한 증거조사로 조사했는가?", "307")
        f.flag("burden", "범죄사실의 증명책임을 검사에게 두었는가?", "2012도8641")
        f.flag("standard", "합리적 의심이 없는 정도의 증명 기준을 적용했는가?", "307")
        f.refs.extend(["275-2", "325"])
    elif fact != "unknown":
        f.hold = "proof_scope_review"
        f.notes.append(
            "구성요건과의 중첩 및 특별 규정을 확인한다. 일률적으로 자유로운 증명으로 처리하지 않는다."
        )


def _weight(f):
    kind = f.choice(
        "kind", "direct indirect mixed", "직접증거와 간접증거 중 무엇을 평가하는가?", "308"
    )
    f.flag("rational", "논리와 경험칙에 따라 증명력을 판단했는가?", "308")
    if kind in {"indirect", "mixed"}:
        f.flag("consistent", "간접사실 사이의 모순을 검토하고 전체를 종합했는가?", "2010도14262")
        f.flag("alternatives", "기록에 근거한 다른 합리적 설명을 검토했는가?", "2010도14262")
    f.notes.append(
        "자유심증은 증거능력 흠결을 치유하지 않는다. 심증의 정도와 결론은 사람이 검토한다."
    )


STEPS = {
    "presumption": _presumption,
    "fairness": _fairness,
    "publicity": _publicity,
    "silence": _silence,
    "surrender": _surrender,
    "property": _property,
    "proof": _proof,
    "weight": _weight,
}
LATE = ("proof", "weight")


def review(inputs, as_of, trial, iv, links):
    if not isinstance(inputs, dict) or not inputs or inputs.keys() - STEPS.keys():
        raise ValueError("invalid principles")
    result = {}
    for name, check in STEPS.items():
        if name not in inputs:
            continue
        raw = inputs[name]
        if not isinstance(raw, dict):
            raise ValueError(name + " must be an object")
        if not as_of or not EFFECTIVE <= as_of <= CHECKED:
            result[name] = Principles(
                as_of, name, "date_review", (), (), ("기준일 검토 필요",), (), {}, {}
            )
            continue
        f = _Facts(name, raw, as_of)
        if name == "silence":
            if raw.get("role") == "suspect" and iv:
                for key in (
                    "suspect",
                    "silence",
                    "no_disadvantage",
                    "use_warning",
                    "assistance",
                    "rights_recorded",
                ):
                    _share(f.data, key, getattr(iv, key), "interview -> silence." + key, links)
            elif raw.get("role") == "accused":
                _share(
                    f.data,
                    "silence",
                    trial.get("hearing", {}).get("silence"),
                    "hearing -> silence",
                    links,
                )
        if name == "publicity" and raw.get("mode") == "removal" and "witness" in trial:
            witness = trial["witness"]
            _share(f.data, "mode", witness.get("mode"), "witness -> publicity.mode", links)
            for key in ("necessity", "restored", "cross"):
                _share(f.data, key, witness.get(key), "witness -> publicity." + key, links)
        check(f)
        result[name] = f.finish(Principles)
    return result


def finish_proof(pending, screens, holds, links, usage, report):
    if not pending:
        return
    limited = usage and usage.purpose in {"impeachment", "refresh"}
    if report and report.purpose != "truth" and not report.reused_for_truth:
        limited = True
    if limited:
        holds.append("proof.limited_use" if "proof" in pending else "weight.limited_use")
    for key, step in pending.items():
        if holds:
            step = replace(
                step,
                route="deferred",
                notes=step.notes + ("선행 쟁점과 사용 범위를 먼저 확인한다.",),
            )
            links.append(key + " deferred")
        screens[key] = step
        if step.route != "criteria_review":
            holds.append(key + "." + step.route)
