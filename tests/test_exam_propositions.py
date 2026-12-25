import json
import sys

import pytest

from law_rag.reasoning.exam_propositions import analyze, analyze_units
from tools.evaluate_choices import main


@pytest.mark.parametrize("kind,ref", [("항소", "358"), ("상고", "374"), ("즉시항고", "405")])
@pytest.mark.parametrize(
    "period,expected",
    [("7일", True), ("1주일", True), ("10일", False), ("2주일", False)],
)
def test_general_period(kind, ref, period, expected):
    frame, hits = analyze(f"{kind}의 제기 기간은 {period}로 한다.", 2025)
    assert hits[0]["references"] == [ref]
    assert hits[0]["truth"] is expected
    assert frame["comparisons"][0]["expected"] == "7일"
    assert frame["method"] == "comparison"


@pytest.mark.parametrize("year", [2018, 2019, None])
def test_no_backdating(year):
    frame, hits = analyze("즉시항고기간은 3일이다", year)
    assert frame["hold"] == "date_review" and not hits


@pytest.mark.parametrize(
    "text",
    [
        "상고의 제기기간은 168시간이다.",
        "특별법상 항소기간은 7일이다.",
        "상고이유서 제출기간은 7일이다.",
        "항소기간은 7일이다. 다만 예외가 있다.",
        "참고로 ④ 항소기간은 7일이다.",
        "체포적부심사를 청구할 수 있다.",
        "피의자는 소환이 없는 때에도 공판준비기일에 출석할 수 있다.",
        "위",
    ],
)
def test_unresolved_or_wrong_scope(text):
    frame, hits = analyze(text, 2026)
    assert frame["hold"] and not hits


@pytest.mark.parametrize(
    "modal,expected",
    [("할 수 있다", True), ("하지 못한다", False), ("할 수는 없다", False)],
)
def test_negative_condition_is_not_the_conclusion(modal, expected):
    frame, hits = analyze("변호인은 피고인의 명시적 의사에 반하지 않는 한 기피 신청을 " + modal)
    assert frame["actors"] == ["변호인", "피고인"]
    assert frame["modality"] == ("허용" if expected else "불허")
    assert hits[0]["truth"] is expected


@pytest.mark.parametrize(
    "actor,expected", [("피의자", True), ("검사", False), ("사법경찰관", False)]
)
def test_designating_actor(actor, expected):
    frame, hits = analyze(
        f"신문에 참여하고자 하는 변호인이 2인 이상인 때에 {actor}가 신문에 참여할 변호인을 지정한다."
    )
    assert frame["quantities"] == [dict(value="2", unit="인", limit="이상")]
    assert frame["comparisons"][0]["claim"] == actor
    assert hits[0]["truth"] is expected


INTRO = "乙이 소재불명이므로 乙의 진술서는 특히 신빙할 수 있는 상태에서 작성되었음이 증명된 경우에 한해 증거능력이 "
REFERENCE = "위 ②의 특신상태의 증명은 개연성이 있다는 정도로 충분하다."


@pytest.mark.parametrize("ending,prior_truth", [("인정된다.", True), ("인정되지 않는다.", False)])
def test_reference_inherits_subject_only(ending, prior_truth):
    q = dict(
        paper=dict(year=2019),
        units=[dict(id=str(i), label=str(i), kind="option") for i in range(1, 4)],
    )
    rows = list(
        analyze_units(
            q,
            [
                ("1", REFERENCE, "option"),
                ("2", INTRO + ending, "option"),
                ("3", REFERENCE, "option"),
            ],
        )
    )
    assert not rows[0][-1]
    assert rows[1][-1][0]["truth"] is prior_truth
    assert rows[2][-1][0]["truth"] is False
    assert rows[2][-1][0]["references"] == ["314", "2012도725"]
    assert rows[2][-2]["referent"] == 2
    assert (
        analyze(REFERENCE.replace("충분하다", "부족하다"), 2019, {2: INTRO + ending})[1][0]["truth"]
        is True
    )


@pytest.mark.parametrize("prior", [{}, {1: INTRO + "인정된다."}, {2: "특신상태는 필요하다."}])
def test_unresolved_reference(prior):
    frame, hits = analyze(REFERENCE, 2019, prior)
    assert not hits and frame["hold"] == "reference_review"


def test_analyze_cli(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["tool", "analyze", "--year", "2026", "상고기간은 9일이다."])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["review_required"] and result["truth"] is False
    assert result["status"] == "proposed"
