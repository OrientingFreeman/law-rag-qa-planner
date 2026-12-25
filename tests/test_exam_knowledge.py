import json
import sys
import pytest

from law_rag.reasoning import exam_knowledge as kb
from law_rag.reasoning.exam_propositions import analyze, is_order_stem
from law_rag.reasoning.exam_evaluation import decide
from tools.evaluate_choices import main


def check(body, value, **kwargs):
    frame, hits = analyze(body, **kwargs)
    assert frame["method"] == "knowledge" and frame["knowledge_version"] == kb.VERSION
    assert len(hits) == 1 and hits[0]["truth"] is value
    assert hits[0]["references"]
    assert all(c["module"].startswith("kr.criminal.") for c in frame["comparisons"])
    return frame


@pytest.mark.parametrize(
    "reason,form,ref",
    [
        ("공소시효가 완성된", "면소판결", "326"),
        ("일반사면이 있는", "면소판결", "326"),
        ("피고인이 사망한", "공소기각결정", "328"),
        ("검사가 공소를 취소한", "공소기각결정", "328"),
        ("친고죄에서 고소가 적법하게 취소된", "공소기각판결", "327"),
        ("피고인에 대하여 재판권이 없는", "공소기각판결", "327"),
        ("공소제기의 절차가 법률의 규정에 위반하여 무효인", "공소기각판결", "327"),
    ],
)
@pytest.mark.parametrize("proposed", ["공소기각판결", "공소기각결정", "면소판결", "무죄판결"])
def test_remedy_matrix(reason, form, ref, proposed):
    frame = check(f"{reason} 경우에는 법원은 {proposed}을 선고하여야 한다.", form == proposed)
    assert frame["comparisons"][0]["references"] == [ref]


@pytest.mark.parametrize("label", ["구속된", "미성년자인", "70세 이상인"])
@pytest.mark.parametrize("end,truth", [("해야 한다", True), ("하지 않아도 된다", False)])
def test_mandatory_defense(label, end, truth):
    check(f"피고인이 {label} 경우 변호인이 없으면 법원은 직권으로 국선변호인을 선정{end}.", truth)


@pytest.mark.parametrize(
    "proc,truth", [("일반공판", True), ("즉결심판", False), ("약식", True), ("간이공판", True)]
)
def test_scope_switch(proc, truth):
    check(f"{proc}절차에서는 자백보강법칙이 적용된다.", truth)


def test_compound_inherits_scope_not_polarity():
    result = check(
        "약식절차에서 자백배제법칙은 적용되지만 자백보강법칙과 전문법칙은 적용되지 않는다.", False
    )
    assert result["operator"] == "all"
    assert [c["matched"] for c in result["comparisons"]] == [True, False, True]
    check(
        "일반공판에서는 자백보강법칙이 적용되지만 즉결심판에서는 자백보강법칙이 적용되지 않는다.",
        True,
    )
    check(
        "공소시효가 완성된 때에는 면소판결을 해야 한다. 피고인이 사망한 때에는 면소판결을 해야 한다.",
        False,
    )


@pytest.mark.parametrize(
    "text",
    [
        "피고인이 69세 이상인 때 변호인이 없으면 법원은 직권으로 변호인을 선정하여야 한다.",
        "특별사면이 있는 경우 법원은 면소판결을 해야 한다.",
        "공소시효가 완성된 경우에 해당하므로 면소판결을 해야 한다.",
        "즉결심판에서는 전문법칙이 적용된다.",
        "즉결심판에서는 자백배제법칙이 적용되지만",
        "약식절차에서는 자백보강법칙과 미확인법칙이 적용된다.",
        "일반공판에서는 자백보강법칙이 적용되지만 예외가 있다.",
        "공소시효가 완성된 때에는 면소판결을 해야 한다. 다만 별도 사정이 있다.",
        "피고인은 유죄판결 확정 시까지 무죄로 추정된다. 모르는 주장이다.",
        "간이공판절차가 적용된다.",
        "다른 법률에 따르면 검사는 피고인의 이익을 위하여 상소할 수 있다.",
    ],
)
def test_no_partial_guess(text):
    assert not analyze(text)[1]


@pytest.mark.parametrize(
    "amount,truth",
    [
        ("20만원 이하", True),
        ("200000원 이하", True),
        ("20만원 미만", False),
        ("30만원 이하", False),
    ],
)
def test_threshold(amount, truth):
    check(f"즉결심판의 대상은 {amount}의 벌금, 구류 또는 과료에 처할 사건이다.", truth)


def test_date_blocks_whole_claim():
    s = "재심청구인이 재심의 청구를 한 후 청구에 관한 결정이 확정되기 전에 사망한 경우 재심청구절차는 종료한다."
    for year in (None, 2013, 2027):
        frame, hits = analyze(s, year)
        assert (
            not hits
            and frame["hold"] == "date_review"
            and frame["comparisons"][0]["matched"] is None
        )
    check(s, True, year=2025)


def test_default_order_requires_fully_parsed_alternatives():
    stem = "공판기일의 절차 진행을 순서대로 바르게 나열한 것은?"
    assert is_order_stem(stem)
    assert not is_order_stem("공판기일의 절차 진행을 순서대로 잘못 나열한 것은?")
    order = "진술거부권 고지 → 인정신문 → 모두절차 → 증거조사 → 피고인신문"
    check(order, True, ordered=True)
    check(order.replace("증거조사 → 피고인신문", "피고인신문 → 증거조사"), False, ordered=True)
    assert not analyze(order)[1]
    assert not analyze(order.replace("인정신문", "미상"), ordered=True)[1]
    q = dict(stem=stem, options=[dict(position=i, body="절차") for i in range(1, 5)])
    units = [dict(status="proposed", truth=t) for t in (True, False, None, False)]
    assert decide(q, units) == (None, "incomplete_order")


def test_catalog_references(monkeypatch, capsys):
    records = kb.catalog()
    assert len(records["norms"]) == len(kb.NORMS)
    for norm in records["norms"]:
        assert norm["authorities"] and all(ref["title"] for ref in norm["authorities"].values())
    monkeypatch.setattr(sys, "argv", ["tool", "knowledge", "--reference", "2001도2902"])
    main()
    assert {r["topic"] for r in json.loads(capsys.readouterr().out)["norms"]} == {
        "time.start",
        "time.penalty",
        "relation.dismissal.expiry",
    }
    with pytest.raises(ValueError):
        kb.Norm(kb.court.Court, "not-in-module", "법원", "조건", "효과", "결과")
