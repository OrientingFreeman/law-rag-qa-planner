"""Fictional language fixtures. No exam or docket-specific conditions."""

from dataclasses import replace
import pytest
from law_rag.reasoning.auto570 import Reader, extract, digest
from law_rag.reasoning.integrated274_core import Query

LINE = "검사가 신청하는 경우 법원은 기록을 확인할 수 있다."
DAY = "2010-01-01"


def doc(text=LINE, **updates):
    return dict(
        dict(
            key="a",
            ref="fixture",
            day=DAY,
            heading="",
            summary=text,
            body="【주 문】\n무관\n【이 유】\n1. " + text,
        ),
        **updates,
    )


def test_spans_and_dates():
    d = doc()
    (rule,) = extract(d)
    assert (rule.condition, rule.effect) == (
        "검사가 신청하는 경우",
        "법원은 기록을 확인할 수 있다.",
    )
    r = Reader([d])
    q = Query(LINE, DAY)
    c, log = r.decide(q)
    assert c["state"] == "TRUE" and log["eligible"] == ["a"]
    t = c["proofs"][0]["trace"][0]
    assert t["hash"] == digest(d["body"][slice(*t["span"])])
    assert r.decide(replace(q, day="2009-12-31"))[1]["hits"] == []
    for key in ["hold", "context", "goal", "topic"]:
        assert r.decide(replace(q, **{key: "veto"}))[0]["state"] == "UNKNOWN"
    d["body"] += "변경"
    with pytest.raises(ValueError):
        r.decide(q)


@pytest.mark.parametrize(
    "tail",
    [
        " 다만 제외한다.",
        "\n다만 예외가 있다.",
        "\n대법관의 반대의견",
        " 별개의견",
        " 보충의견",
    ],
)
def test_limits(tail):
    assert Reader([doc(LINE + tail)]).decide(Query(LINE, DAY))[0]["proofs"] == []


def test_unbound_or_case_specific():
    for d in [
        doc(body=LINE),
        doc(summary=""),
        doc("이 사건에서 " + LINE),
        doc(body="【이유】\n반대의견\n" + LINE),
    ]:
        assert not any(not r.barriers for r in extract(d))
    with pytest.raises(ValueError):
        Reader([doc(), doc()])
