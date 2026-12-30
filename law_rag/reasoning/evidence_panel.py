"""Historical, hand-structured inputs to an isolated diagnostic. No answer field."""

from dataclasses import dataclass
from .model_isolation import request
from .exam_modality import standard
from .exam_reason_catalog import SPLIT, SEPARATE
from .exam_live import digest


@dataclass(frozen=True)
class Panel:
    key: str
    offset: int
    span: int
    width: int
    when: str
    effect: str
    facts: str
    boundary: str


# Private ticket digest -> unit and normalized spans in summary and majority reasons.
# These annotations must never be used in the proof engine or a held-out evaluation.
PANELS = {
    "2f71c6d8138c2e08cb296ee6b8df68d206d100cc350ccff7879ef06220008e96": Panel(
        "p135788.1",
        0,
        12,
        168,
        "제33조 제1항 제1호, 당해 사건에서의 구속",
        "별건 구속이나 다른 사건 수형은 이 사유에서 제외",
        "당해 사건 구속과 별건 구속을 구별",
        "다른 국선변호인 선정 사유도 같은 범위인가?",
    ),
    "88cb4fb790bd9741ec28d4bc5ecb3ad4ab3d5f3fac003d461f69fff2e444c149": Panel(
        "p602459.1",
        0,
        77,
        95,
        "포괄일죄의 전체 기간·방법·피해자 또는 상대방 및 횟수 또는 피해액 합계 명시",
        "개별 행위의 구체적 특정 없이도 범죄사실 특정",
        "개별 내역 생략, 전체 범행 정보 기재",
        "전체 범행 정보까지 빠진 경우에도 같은가?",
    ),
    "55dda4a955d8d99352de3db88211ff37a2b88706071f374e7a8caee2d2013569": Panel(
        "p116416.1",
        0,
        130,
        181,
        "검사 신문에서 인정 후 변호인 신문에서 범의 또는 공소사실 부인",
        "간이공판 심판 대상에서 제외",
        "검사 신문 시 인정, 변호인 신문 시 부인",
        "처음의 인정만 있고 나중의 부인이 없다면?",
    ),
    "035e1e92e8ab87e37121c712a933c12684db03510134ec1b30ffd210bdddef97": Panel(
        "p173631.1",
        0,
        1181,
        301,
        "제314조에 따른 참고인 진술·작성의 특신상태 증명",
        "단순 개연성은 부족, 합리적 의심 배제 필요",
        "제314조 적용, 쟁점은 특신상태의 증명 정도",
        "반대신문 기회가 보장된 통상 절차도 이 사안인가?",
    ),
    "4ceb6582ad0d7803d6789db033a23e21563f1fe28e6955f320c89f7f70c5c7c2": Panel(
        "p107454.1",
        81,
        131,
        78,
        "공소사실 첫머리의 소년부송치처분 및 직업 없음 기재가 피고인 특정에 해당",
        "이 기재로 무죄추정이나 평등 조항을 위반하지 않음",
        "첫머리에 소년부송치처분과 무직 기재",
        "피고인 특정과 무관한 전력을 나열한 경우도 같은가?",
    ),
    "3219e180a81c3d96305e9201ad90ff7a6ca5ffb8f18bd61da154c0b452ac73ba": Panel(
        "p225633.1",
        91,
        1759,
        172,
        "피고인 단독 항소, 형 동일, 취업제한기간 연장",
        "전체적으로 불리한 변경이므로 불허",
        "항소인은 피고인뿐, 형 유지, 취업제한 연장",
        "검사도 항소했거나 제한기간이 그대로라면?",
    ),
    "fd5b512496612ed422c9129607b0a543f95f6ca9f46f61a1b075f81eee0f25be": Panel(
        "p97405.3",
        45,
        1923,
        23,
        "피고인이 검사가 제시한 증거 전부에 일괄 동의",
        "일괄 방식만으로 동의의 효력을 부정하지 않음",
        "검사 제시 증거 전부에 대한 피고인의 동의 표시",
        "아무런 동의 표시가 없던 경우도 같은가?",
    ),
    "2de1decf16a1e424cacf85262aaaea1160245e8fa1602aaadae7167823732613": Panel(
        "p100367.1",
        93,
        360,
        64,
        "세관공무원이 시가감정 업무 경험과 세관 기준·신고가격을 토대로 감정서 작성",
        "직무상 공문서로 제315조 제1호 적용",
        "특별한 자격 없음, 세관 감정 경력 4~5년, 기준과 신고가격 참작",
        "같은 내용이라도 사인이 직무 밖에서 작성했다면?",
    ),
}


def bind(panel, unit, asof, doc, raw, summary):
    if (
        not unit["day"]
        or unit["day"] > asof
        or doc["day"] != unit["day"]
        or doc["ref"] != unit["ref"]
        or doc["change"]
        or doc["disputed"]
        or digest(raw) != doc["full"]
        or digest(summary) != doc["summary"]
        or panel.key.split(".")[0] != unit["source"]
    ):
        raise ValueError("unmatched or contested authority")
    parts = SPLIT.split(raw)
    if len(parts) != 2:
        raise ValueError("ambiguous reasons")
    reasons = standard(SEPARATE.split(parts[1], 1)[0])
    text = standard(unit["body"])
    fragment = text[panel.offset : panel.offset + panel.width]
    if (
        not text
        or text not in standard(summary)
        or len(fragment) != panel.width
        or panel.width < 20
        or fragment != reasons[panel.span : panel.span + panel.width]
    ):
        raise ValueError("unmatched passage")
    return digest([panel.key, doc["full"], doc["summary"], fragment])


def treatments(tag, data, panel, proof):
    unit = data["sources"][panel.key]
    material = unit["body"]
    for arm, extra in (
        ("C", ""),
        ("D", "\n요건 " + panel.when + "\n효과 " + panel.effect),
        ("E", "\n사안 정리 " + panel.facts),
        ("F", "\n반대 가정 검토(사안의 사실이 아님) " + panel.boundary),
    ):
        material += extra
        yield request(tag, arm, data["claim"], data["context"], material, [panel.key, proof])
