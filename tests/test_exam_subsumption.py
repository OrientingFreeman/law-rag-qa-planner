"""Counterexamples to transfer of one person's or one provision's effects."""

import json
import sys

import pytest

from law_rag.reasoning.exam_propositions import analyze
from law_rag.reasoning.exam_subsumption import split_claim
from tools.evaluate_choices import main, probe
from tools.exam_holdout import parse_paper

VIDEO = (
    "검사가 대검찰청 진술분석관에게 진술 분석을 의뢰했다. "
    "진술분석관이 피해자를 면담하고 그 내용을 녹화한 영상녹화물이 증거로 제출되었다."
)
FILE = "이 사건 영상녹화물은 형사소송법 제313조제1항에 따라 증거능력이 인정될 수 없다."
TIME = (
    "A와 B는 합동하여 2018. 6. 10. 재물을 훔친 후 함께 도주하였다. "
    "특수절도 법정형은 1년 이상 10년 이하의 징역이다. "
    "B는 형사처분을 면할 목적으로 일본으로 출국하여 2년간 도피하였다. "
    "B는 현지에서 체포되어 징역 3년의 형을 선고받고 복역한 후 출소하여 귀국하였다."
)
FLIGHT = "B의 국외도피로 인한 공소시효 정지는 A에게도 효력을 미친다."
PRISON = (
    "B가 일본에서 수감되어 있던 3년이 형사처분을 면할 목적과 양립할 수 없는 객관적 사정에 해당한다면, "
    "B에 대한 공소제기는 2030. 6. 9. 24시까지 가능하다."
)
TRIAL = "일반공판에서 피고인 乙은 임의로 자백하였다. 자백이 유일한 증거이다."
GUILT = "乙의 자백만으로 유죄를 인정할 수 있다."
SUBMIT = (
    "사법경찰관 K는 A로부터 카메라를 임의제출 받아 영치하였지만 사후에 영장을 발부받지는 않았다."
)
WARRANT = "카메라는 사후영장이 필요하다."


def check(passage, text, expected, year=2026):
    frame, hits = analyze(text, year, passage=passage)
    report = frame["case"]
    assert report["truth"] is expected, report
    if expected is None:
        assert not hits and report["holds"]
    else:
        assert len(hits) == 1 and hits[0]["truth"] is expected and hits[0]["references"]
        assert frame["hold"] is None
    return report


@pytest.mark.parametrize("para,doc", [(4, "진술조서"), (5, "진술서"), (6, "검증조서")])
@pytest.mark.parametrize("asserted", [True, False])
def test_specific_document_and_conclusion(para, doc, asserted):
    phrase = "해당하므로" if asserted else "해당하지 않으므로"
    q = f"위 영상녹화물은 {doc}에 {phrase}, 제312조 제{para}항에 따라 증거능력이 인정되지 않는다."
    result = check(VIDEO, q, not asserted)
    assert "2023도15133" in result["references"]
    assert result["steps"][-1]["matched"] and result["steps"][-2]["matched"] != asserted
    check(VIDEO, q.replace(f"제{para}항", "제1항"), None)


def test_original_offsets_and_dependencies():
    result = check(VIDEO, FILE, True)
    facts = result["facts"]
    a, b = facts["피해자면담"]["span"]
    assert VIDEO[a:b] == "진술분석관이 피해자를 면담하고"
    known = set(facts)
    for step in result["steps"]:
        assert set(step["inputs"]) <= known and step["references"]
        known.add(step["id"])
    check(VIDEO, "위 영상녹화물은 증거능력이 없다.", None)


@pytest.mark.parametrize(
    "change",
    [
        ("검사가", "가족이"),
        ("피해자", "다른 사람"),
        ("대검찰청", "민간"),
        ("녹화한", "녹화하지 않은"),
        ("제출되었다", "제출되지 않았다"),
        ("면담하고", "면담하지 않고"),
        ("의뢰했다", "의뢰하지 않았다"),
    ],
)
def test_missing_role_does_not_mean_false(change):
    check(VIDEO.replace(*change), FILE, None)


@pytest.mark.parametrize("year", [None, 2012, 2023, 2024, 2027])
def test_time_window(year):
    check(VIDEO, FILE, None, year)


def test_no_double_counting():
    check(VIDEO + VIDEO, FILE, None)
    check(VIDEO, FILE + " 다만 별도 사정이 있다.", None)


@pytest.mark.parametrize("years,expected", [(1, 5), (4, 5), (5, 7), (9, 7), (10, 10), (15, 10)])
def test_thresholds(years, expected):
    passage = f"법정형은 {years}년 이하의 징역이다. 일반 공소시효 규정을 적용한다."
    check(passage, f"공소시효기간은 {expected}년이다.", True)
    check(passage, f"공소시효기간은 {expected+1}년이다.", False)
    check(passage, "특수절도죄의 공소시효기간은 10년이다.", None)
    check(passage + " 특별법이 있다.", f"공소시효기간은 {expected}년이다.", None)


def test_deadline_and_counterfactual_are_local():
    report = check(TIME, PRISON, True)
    assert report["steps"][-1]["value"] == "2030-06-09"
    assert set(report["references"]) >= {"형법331", "66", "249", "252", "253", "2008도4101"}
    check(TIME, PRISON.replace("2030", "2033"), False)
    check(TIME, PRISON.split(", ")[1], None)
    check(TIME, FLIGHT, False)
    check(TIME, FLIGHT.replace("미친다", "미치지 않는다"), True)
    check(TIME, FLIGHT.replace("A", "B"), None)
    check(
        TIME,
        "A와 B가 국내에서 도피하다가 3개월 후 함께 체포되었다면, 이들에 대한 공소제기는 2028년 6월 9일 24시까지 가능하다.",
        True,
    )
    check(TIME, PRISON, True)


@pytest.mark.parametrize(
    "replacement",
    [
        ("일본", "한국"),
        ("B는 형사", "A는 형사"),
        ("3년의 형", "5년의 형"),
        ("2018.", "2005."),
        ("2018.", "2030."),
        ("2018.", "2018.13."),
        ("면할 목적으로", "받기 위해"),
        ("10년 이하", "4년 이하"),
        ("B는 현지", "A는 현지"),
    ],
)
def test_never_assume_the_same_person_intent_or_period(replacement):
    check(TIME.replace(*replacement), PRISON, None)


def test_single_actor_leap_day_and_missing_stay():
    context = (
        "A는 2020.2.29. 범행을 마쳤다. 법정형은 4년 이하의 징역이다. 일반 공소시효를 적용한다."
    )
    claim = "A에 대한 공소제기는 2025년 2월 28일 24시까지 가능하다."
    check(context, claim, None)
    check(context + " 정지 사유가 없다.", claim, True)
    check(context + " 정지 사유가 없다.", claim.replace("28일", "29일"), None)


def test_submission_identity():
    check(SUBMIT, WARRANT, False)
    check(SUBMIT, WARRANT.replace("카메라", "휴대전화"), None)
    check(SUBMIT.replace("임의제출", "강제로 제출"), WARRANT, None)
    check(SUBMIT.replace("A로부터", "K로부터"), WARRANT, None)
    check(SUBMIT + " 다른 전자정보도 발견했다.", WARRANT, None)


@pytest.mark.parametrize(
    "proc,applicable",
    [("일반공판", True), ("간이공판", True), ("약식절차", True), ("즉결심판", False)],
)
def test_exception_is_not_permission_to_convict(proc, applicable):
    case = TRIAL.replace("일반공판", proc)
    check(case, GUILT, False if applicable else None)
    check(case, "乙의 자백에는 보강법칙이 적용된다.", applicable)
    check(case, "乙의 자백에는 배제법칙이 적용된다.", True)
    check(case.replace("임의로", "고문으로"), GUILT, False)
    check(case, GUILT.replace("乙", "甲"), None)


def test_conjunction_does_not_skip_a_missing_fact():
    compound = "乙의 자백에는 보강법칙이 적용된다. 그리고 " + GUILT
    result = check(TRIAL, compound, False)
    assert result["operator"] == "all" and len(result["parts"]) == 2
    check(TRIAL.split(".")[0] + ".", compound, None)
    check(TRIAL, compound.replace("그리고", "또는"), True)
    assert split_claim("A또는B가있다") is None


@pytest.mark.parametrize(
    "join,wanted",
    [("있고,", False), ("있다. 그리고", False), ("있거나,", True), ("있다. 또는", True)],
)
def test_multi_statute(join, wanted):
    text = f"검사는 감정에 참여할 수 {join} 변호인은 증인신문에 참여할 수 없다."
    frame, hits = analyze(text, 2026)
    assert hits[0]["truth"] is wanted and set(hits[0]["references"]) == {"176", "163"}
    assert frame["method"] == "composition"
    assert not analyze(text.replace("변호인", "피의자"), 2026)[1]


def test_selection_requires_all_and_has_no_order_signal():
    row = [
        "옳지 않은 것은? " + TRIAL,
        GUILT,
        "乙의 자백에는 보강법칙이 적용된다.",
        "乙의 자백에는 배제법칙이 적용된다.",
        GUILT.replace("있다", "없다"),
    ]
    for i in range(4):
        result = probe([row], 2026, raw_paper=True)
        assert result["answered"] == 1 and result["proposed"] == 4
        row.insert(1, row.pop())
    row[2] = "미확인 사실이다."
    assert not probe([row], 2026, raw_paper=True)["answered"]


def test_cli_emits_review_trace(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["lc", "analyze", FILE, "--year", "2026", "--passage", VIDEO])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["truth"] and result["review_required"]
    assert result["proposition"]["case"]["steps"][-1]["status"] == "satisfied"


def test_military_paper_boundaries():
    s = "형사소송법(7급) 8 - 1\n형사소송법(7급)\n(과목코드 : 133)\n2026년 군무원 채용시험 응시번호 : 성명 :\n"
    s += "\n".join(f"{i}. 옳은 것은? ① 가 ② 나 ③ 다 ④ 라" for i in range(1, 26))
    s += "\n" + "\n".join(f"형사소송법(7급) 8 - {i}" for i in range(2, 9))
    assert len(parse_paper(s, 2026)) == 25
    with pytest.raises(ValueError):
        parse_paper(s.replace("8 - 2", "8 - 3"), 2026)
    with pytest.raises(ValueError):
        parse_paper(s.replace("다 ④", "다 ① ④"), 2026)


@pytest.mark.parametrize("stem", ["가장 적절한 것은?", "가장 적절하지 않은 것은?"])
def test_relative_stem_never_answers_with_missing_options(stem):
    q = [
        stem,
        "검사는 감정에 참여할 수 있다.",
        "검사는 감정에 참여할 수 없다.",
        "다른 문장이다.",
        "나머지이다.",
    ]
    result = probe([q], 2026)
    assert result["statuses"] == {"incomplete_comparison": 1} and result["answered"] == 0


def test_key_form_and_original_indices():
    from tools.check_exam_holdout import compare_booklet

    row = "15 형사소송법 나 2 " + "1 " * 23 + "4"
    assert compare_booklet(row, [(2, 1), (25, 4)]) == 2
    assert compare_booklet(row, [(1, 1)]) == 0
    for invalid in [row + " 1", row.replace("나", "가"), row + "\n" + row]:
        with pytest.raises(ValueError):
            compare_booklet(invalid, [(1, 2)])
    with pytest.raises(ValueError):
        compare_booklet(row, [(25, 4), (25, 1)])


def test_negative_and_uncertain_premises_cannot_be_dropped():
    check(
        "법정형은 5년 이하의 징역이다. 일반 공소시효를 적용하지 않는다.",
        "공소시효 기간은 7년이다.",
        None,
    )
    check(TRIAL.replace("이다.", "였다는 주장이 있다."), GUILT, None)
    check(VIDEO + " 그러나 사적으로 제작한 것이었다.", FILE, None)
