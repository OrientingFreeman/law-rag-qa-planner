"""Small, constructed contrast sets for Korean legal roles and predicates."""

import json
import sys
from itertools import product

import pytest

from law_rag.reasoning.exam_evaluation import decide
from law_rag.reasoning.exam_knowledge import catalog
from law_rag.reasoning.exam_propositions import analyze
from law_rag.reasoning.exam_semantic import RELATIONS, ROLE_PATTERNS, task
from tools.evaluate_choices import main

# Different word order, polarity, and deontic force. No source question IDs.
FRAMES = [
    ("guardian", "피해자의 법정대리인은", "본인의 고소권이 이미 소멸해도", "독립적으로 고소", True),
    ("bail_new", "법원은", "새로운 중요 증거가 발견되었다는 이유만으로", "보석을 취소", False),
    ("own_evidence", "법원은", "당사자의 신청 없이", "증거를 조사", True),
    ("hearing_date", "재판장은", "직권으로", "공판기일을 변경", True),
    ("victim", "피해자는", "소송이 계속 중에는", "재판장에게 소송기록 열람·등사를 신청", True),
    ("bail_forfeit", "법원은", "보석을 취소한 뒤에도", "별도로 보증금의 몰수결정을 ", True),
    (
        "simple_order",
        "법원은",
        "피고인이 공판정에서 공소사실을 자백하면",
        "해당 공소사실에 한하여 간이공판절차로 심판할 것을 결정",
        True,
    ),
    ("appeal_benefit", "피고인은", "적법한 면소판결에 대해", "무죄를 주장하여 상소", False),
    (
        "reject_warrant",
        "검사는",
        "지방법원 판사가 구속영장 청구를 기각하면",
        "항고 또는 준항고로 불복",
        False,
    ),
    (
        "bail_days",
        "법원은",
        "특별한 사정이 없으면",
        "보석 청구를 받은 날로부터 일주일 이내에 보석 여부를 결정",
        True,
    ),
    (
        "petition_notice",
        "법원은",
        "재정신청서를 송부받은 경우",
        "송부받은 날로부터 10일 이내에 피의자 외에 재정신청인에게도 그 사유를 통지",
        True,
    ),
    ("inform", "재판장은", "형을 선고할 때", "피고인에게 상소기간과 상소할 법원을 고지", True),
]


def variants():
    for name, actor, condition, action, allowed in FRAMES:
        endings = (
            ["해야 한다", "하지 않으면 안 된다", "할 의무가 없다", "하지 않아도 된다"]
            if name in {"bail_days", "petition_notice", "inform"}
            else [
                "하는 것이 가능하다",
                "할 수 없는 것은 아니다",
                "하지 못한다",
                "할 수 있다고 할 수 없다",
            ]
        )
        for order, (i, end) in product(
            [(actor, condition), (condition, actor)], enumerate(endings)
        ):
            yield name, ", ".join(order) + " " + action + end + ".", (i < 2) == allowed


@pytest.mark.parametrize("name,text,truth", list(variants()))
def test_roles(name, text, truth):
    frame, hits = analyze(text)
    assert len(hits) == 1 and hits[0]["truth"] is truth
    assert frame["comparisons"][0]["topic"] == "relation.general." + name


def test_registry():
    assert set(ROLE_PATTERNS) == {f[0] for f in FRAMES}
    norms = {n["topic"]: n for n in catalog()["norms"]}
    assert len(RELATIONS) >= 200
    for key, rule in RELATIONS.items():
        assert set(rule.refs.split()) == set(norms[key]["authorities"])
        assert rule.actor and rule.condition and rule.effect
        assert rule.since <= rule.until


@pytest.mark.parametrize(
    "text",
    [
        "피해자의 친족은 본인의 고소권이 이미 소멸해도 독립적으로 고소할 수 있다.",
        "재판장은 직권으로 공판기일을 변경해야 한다.",
        "직권으로 검사는 공판기일을 변경할 수 있다.",
        "피고인이 수사기관에서 공소사실을 자백하면 법원은 해당 공소사실에 한하여 간이공판절차로 심판할 것을 결정할 수 있다.",
        "법원은 특별한 사정이 없으면 보석 청구를 받은 날부터 8일 이내에 결정해야 한다.",
        "특별한 사정이 있으면 법원은 보석 청구를 받은 날부터 7일 이내에 결정해야 한다.",
        "법원은 직권으로 증거를 조사할 수 있고, 알 수 없는 예외가 있다.",
        "법원은 직권으로 증거를 조사할 수 있다. 다만 예외가 있다.",
        "법원은 직권으로 증거를 조사@허용",
        "피고인만 항소한 항소심판결에 대해 검사만 상고한 경우 상고심에서도 불이익변경금지의 원칙이 적용된다.",
    ],
)
def test_no_nearest_match(text):
    frame, hits = analyze(text, 2026)
    assert not hits and frame["hold"]


def test_all_and_polarity():
    f, hits = analyze(
        "재판장은 직권으로 공판기일을 변경할 수 있고, 법원은 당사자의 신청 없이 증거를 조사하지 못한다."
    )
    assert f["operator"] == "all" and not hits[0]["truth"]
    assert [v["matched"] for v in f["comparisons"]] == [True, False]
    f, hits = analyze(
        "법원은 직권으로 증거를 조사할 수 있다. 피고인이 사망한 때에는 공소기각결정을 해야 한다."
    )
    assert f["operator"] == "all" and hits[0]["truth"]


def test_notice_and_omission():
    _, hits = analyze(
        "법원은 재정신청서를 송부받은 때에는 송부받은 날부터 10일 이내에 피의자 이외에 재정신청인에게도 그 사유를 통지하여야 한다."
    )
    assert hits[0]["truth"] and hits[0]["references"] == ["262", "procedure-rule-120"]
    for ending, truth in [("된다", False), ("되는 것은 아니다", True), ("되지 아니한다", True)]:
        _, hits = analyze("공판조서에 기재되지 않은 사항에 대해 그 부존재가 증명" + ending)
        assert hits[0]["truth"] is truth


def test_historical_window():
    text = "약식명령에 대하여 피고인만이 정식재판을 청구한 사건에서 약식명령의 형보다 무거운 형을 선고할 수 있다."
    assert not analyze(text, 2016)[1][0]["truth"]
    for year in (None, 2018, 2026):
        f, hits = analyze(text, year)
        assert f["hold"] == "date_review" and f["comparisons"][0]["until"] == 2017 and not hits


def test_property_is_not_general_truth(monkeypatch, capsys):
    text = "적법한 절차에 따르지 아니하고 수집한 증거는 증거로 할 수 없다."
    assert analyze(text)[1][0]["truth"]
    assert not analyze(text, scope="strict")[1]
    stem = "헌법에서 명시적으로 규정하고 있는 것만을 모두 고르면?"
    assert task(stem).scope == "constitution"
    monkeypatch.setattr(sys, "argv", ["evaluate_choices", "analyze", "--stem", stem, text])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["truth"] is False and result["proposition"]["scope"] == "constitution"


@pytest.mark.parametrize(
    "stem,bodies,expected",
    [
        ("다음 설명 중 옳은 항목의 개수는?", ["0개", "1개", "2개", "3개"], 3),
        (
            "다음 설명으로 옳은 것(○)과 옳지 않은 것(×)을 바르게 연결한 것은?",
            ["○○×", "×○×", "×××", "○×○"],
            4,
        ),
        (
            "엄격한 증명의 대상이 되는 것만을 모두 고른 것은?",
            ["ㄱ, ㄴ", "ㄱ, ㄷ", "ㄴ, ㄷ", "ㄱ"],
            2,
        ),
    ],
)
def test_combinations(stem, bodies, expected):
    q = dict(
        stem=stem,
        passage="ㄱ. 가\nㄴ. 나\nㄷ. 다",
        extra="",
        options=[dict(position=i, body=v) for i, v in enumerate(bodies, 1)],
        units=[dict(kind="statement", label=k) for k in "ㄱㄴㄷ"],
    )
    units = [dict(status="proposed", truth=v, origin="passage") for v in [True, False, True]]
    assert decide(q, units) == (expected, "candidate")
    units[0]["truth"] = None
    assert decide(q, units)[0] is None
    units[0]["truth"] = True
    q["options"][0]["body"] = bodies[1]
    assert decide(q, units)[0] is None
    q["options"][0]["body"] = "?"
    assert decide(q, units)[0] is None
    q["options"][0]["body"] = bodies[0]
    q["passage"] = ""
    assert decide(q, units)[0] is None
