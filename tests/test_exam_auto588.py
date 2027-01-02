import pytest
from law_rag.reasoning.auto588 import Reader, direct
from law_rag.reasoning.integrated274_core import Query

TEXT = "검사가 신청한 경우 법원은 기록을 확인할 수 있다."
DATE = "2010-01-01"


def document(s=TEXT, key="a", ref="2009도100", day=DATE):
    return dict(
        key=key,
        day=day,
        ref=ref,
        summary="",
        heading="",
        body="【주 문】\n무관\n【이 유】\n1. " + s,
    )


def test_missing_summary_and_binding():
    d = document()
    (r,) = direct(d)
    assert r.condition == "검사가 신청한 경우"
    assert r.effect == "법원은 기록을 확인할 수 있다"
    assert d["body"][slice(*r.trace()["span"])] == r.text
    reader = Reader([d])
    assert reader.decide(Query(TEXT, DATE))[0]["state"] == "TRUE"
    d["body"] += " 다만 예외가 있다."
    with pytest.raises(ValueError):
        reader.decide(Query(TEXT, DATE))


@pytest.mark.parametrize(
    "s",
    [
        "원심은 " + TEXT,
        "검사가 주장하는 바는 " + TEXT,
        "이 사건에서 " + TEXT,
        TEXT + " 다만 예외가 있다.",
        TEXT + "\n그러나 특정한 경우에는 달리 본다.",
        TEXT + " 대법관의 반대의견",
        TEXT + " 종전 판례를 변경한다.",
        TEXT + " 이 경우에는 특별한 사정이 필요하다.",
    ],
)
def test_exclusions(s):
    assert not list(direct(document(s)))


def test_connected_reason_keeps_both_sentences():
    text = TEXT + " 이 경우 법원은 확인 사실을 통지하여야 한다."
    d = document(text)
    (r,) = direct(d)
    assert r.condition == TEXT[:-1]
    assert r.effect.startswith("이 경우")
    reader = Reader([d])
    assert reader.decide(Query(TEXT, DATE))[0]["state"] == "UNKNOWN"
    assert reader.decide(Query(text, DATE))[0]["state"] == "TRUE"


def test_prospective_hold():
    old = document()
    later = document(
        "대법원 2009도100 판결을 변경한다.", "b", "2011도101", "2012-01-01"
    )
    reader = Reader([later, old])
    assert reader.decide(Query(TEXT, DATE))[0]["state"] == "TRUE"
    assert reader.decide(Query(TEXT, later["day"]))[0]["state"] == "UNKNOWN"


def test_reported_reason_does_not_become_the_holding():
    assert not list(direct(document("원심 판단의 요지는 다음과 같다.\n" + TEXT)))
