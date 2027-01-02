from dataclasses import replace
import pytest
from law_rag.reasoning.auto576 import Reader, analyze
from law_rag.reasoning.integrated274_core import Query

BASE = "검사가 신청한 경우 법원은 선고 전에 기록을 제출할 수 있다."
DATE = "2015-01-01"


def court(k, s, day=DATE):
    return dict(day=day, key=k, body="【이 유】\n" + s, summary=s, heading="")


def judge(text, other=BASE):
    return Reader([court("a", other)]).decide(Query(text, DATE))[0]["state"]


@pytest.mark.parametrize(
    "old,new,expected",
    [
        ("할 수 있다", "하는 것이 허용된다", "TRUE"),
        ("할 수 있다", "할 수 없다", "FALSE"),
        ("할 수 있다", "하여야 한다", "UNKNOWN"),
        ("검사가", "피고인이", "UNKNOWN"),
        ("제출", "발부", "UNKNOWN"),
        ("선고 전", "선고 후", "UNKNOWN"),
        ("경우", "경우에만", "UNKNOWN"),
        ("신청한", "신청하지 않은", "UNKNOWN"),
    ],
)
def test_scope(old, new, expected):
    assert judge(BASE.replace(old, new)) == expected


def test_obligation_and_limits():
    must = BASE.replace("할 수 있다", "하여야 한다")
    assert judge(must.replace("하여야 한다", "해야 한다"), must) == "TRUE"
    assert judge(must.replace("하여야 한다", "할 의무가 없다"), must) == "FALSE"
    for s in [
        BASE.replace("경우", "경우에만"),
        BASE.replace("신청한", "신청하거나 동의한"),
    ]:
        assert judge(s.replace("있다", "없다"), s) == "UNKNOWN"
    f, _ = analyze(BASE)
    assert f.actors and f.actions and f.times and f.direction


def test_off_list_veto_and_future():
    r = Reader(
        [court("a", BASE), court("b", BASE.replace("있다", "없다"), "2016-01-01")]
    )
    r.rank = lambda q: ["a"]
    q = Query(BASE, DATE)
    assert r.decide(q)[0]["state"] == "TRUE"
    c = r.decide(replace(q, day="2016-01-02"))[0]
    assert c["review"] and c["state"] == "CONFLICT" and len(c["proofs"]) == 2
    r.rank = lambda q: []
    assert r.decide(q)[0]["state"] == "UNKNOWN"
