import pytest
from law_rag.reasoning.cases286_events import moment, observe, event


def test_time_and_roles():
    assert moment("2017.2.하순경").precision == "하순"
    assert moment("2020년2월29일").day == 29
    assert observe("甲이 2019. 2. 29. 강취") is None
    s = "丙이 2016. 2. 하순경 丙의 승용차 안에서 丁에게 필로폰 약 0.7g을 교부하였다"
    assert event(s).actor == "丙" and event(s).other == "丁"
    assert event(s.replace("丁", "丙")) is None
    assert event(s + "고 진술하였다") is None


def clinic(date="2015. 3. 2.", hospital="Z병원", owner="丁"):
    before = "의사인 丙이 2015. 3. 2.부터 2016. 4. 2.까지 Z병원의 실제 운영자인 丁에게 월 200만 원을 받고 의사면허증을 대여하였다"
    after = f"의사인 丙은 의사면허가 없는 {owner}과 공모하여 병원을 丙명의로 개설하기로 하였다. 이에 따라 {owner}은 {date} 丙명의로 {hospital}을 개설하였다"
    return f"‘{before}’라는 공소사실을 ‘{after}’라는 내용으로 변경한 경우"


def test_relation_not_score():
    from law_rag.reasoning.cases286_compare import compare

    p = compare(clinic())
    assert p.timing == "shared_start" and "target" not in p.changed
    assert compare(clinic("2014. 1. 1.")).timing == "separate"
    assert "other" in compare(clinic(owner="乙")).changed
    assert "target" in compare(clinic(hospital="Y병원")).changed
    assert not compare(clinic() + " 단, 별건이다")
    assert not compare(clinic().replace("丙은", "甲은"))


def test_shared_course_requires_operator_clinic_and_period():
    from law_rag.reasoning.cases286_identity import grounds, compare

    assert grounds(compare(clinic()))[0] is True
    for s in (clinic(owner="乙"), clinic(hospital="X병원"), clinic(date="2017. 3. 2.")):
        assert grounds(compare(s)) is None


def test_no_partial_or_misbound_evidence():
    from law_rag.reasoning.cases286_evidence import complete, Formula, both, atom
    from law_rag.reasoning.integrated274_core import Query
    from law_rag.reasoning.integrated274_proof import validate

    q = Query("진술", "2016-02-03", context="공통 사실")
    form = Formula(both(atom("act"), atom("record")))
    unit = dict(id="s", hash="h", day="2015-01-01")
    a = ("act", False, [unit])
    b = ("record", True, [unit])
    assert not complete(q, "test", form, [a])
    assert not complete(q, "test", form, [a, b, ("act", True, [unit])])
    assert not complete(q, "test", form, [a, ("record", True, [])])
    p = complete(q, "test", form, [a, b])[0]
    assert p["truth"] is False
    validate(q, p)
    with pytest.raises(ValueError):
        validate(Query(q.text, q.day, context="다른 사실"), p)


def test_exclusion_and_shared_predicate():
    from law_rag.reasoning.cases286_scope import expand, leaves

    f = expand(
        "간이공판절차는 제1심 합의부에 대하여만 인정되고, 제1심 단독판사, 항소심 또는 상고심에서는 인정되지 않는다."
    )
    assert set(leaves(f.result)) == {"single", "panel", "appeal", "final"}
    values = dict(panel=True, single=False, appeal=False, final=False)
    assert f.result.evaluate(values) is True
    assert f.result.evaluate(dict(values, appeal=True)) is False
    assert not expand("간이공판절차는 항소심 또는 상고심 및 제1심 합의부에서는 인정되지 않는다.")
    assert not expand("간이공판절차는 제1심 합의부에 인정되고, 나머지는 예외이다.")


def test_no_short_circuit_on_only():
    from types import SimpleNamespace as NS
    from law_rag.reasoning.cases286_scope import scope
    from law_rag.reasoning.integrated274_core import Query

    day = "2019-04-01"

    def run(text):
        return scope(
            NS(day=day, law=lambda k, _: dict(id=k, day=day, hash="h")),
            Query("간이공판절차는 " + text, day),
        )

    paths, report = run("제1심 단독판사에 대하여만 인정된다.")
    assert not paths and set(report["missing"]) == {"appeal", "final"}
    assert run("제1심 단독판사 또는 제1심 합의부에서 인정된다.")[0][0]["truth"]
