import pytest
from tools.measure658 import verify


def test_reject_incomplete_or_duplicated_population():
    for rows in ([], [dict(claim="A")] * 42):
        with pytest.raises(ValueError):
            verify(rows)


def test_temporal_exclusion():
    from tools.measure658 import available

    docs = {
        k: dict(ref=k, day=d)
        for k, d in [("early", "2010"), ("later", "2016"), ("expired", "2012")]
    }
    assert available(dict(day="2014", hits=list(docs)), docs, {"expired": "2014"}) == [
        "early"
    ]


from law_rag.reasoning import evidence658 as e


def test_review_is_dated_and_expansion_is_bounded():
    body = (
        "【이유】 검사가 신청하면 결정할 수 있다. 이러한 경우 신청서를 제출해야 한다."
    )
    docs = {"a": {"body": body}, "b": {"body": body}}
    x = e.choose("이러한 경우 신청서를 제출해야 한다.", docs, ["b"])
    assert x.key == "b"
    p = e.expand(body, x.span)
    assert p.start < x.span.start and p.verify(body)
    assert not e.choose("신청서", docs, [])
    with pytest.raises(ValueError):
        e.expand(" " + body, x.span)


def test_explicit_roles():
    a = e.frames("검사가 영장을 청구하였다.")
    assert a and a == e.frames("영장이 검사에 의해 청구되었다.")
    assert not e.frames("영장이 청구되었다.")
    assert a != e.frames("피고인이 영장을 청구하였다.")


def test_qualifications():
    s = "원심은 이를 인정할 수 있다고 판단하였다."
    assert set(e.warnings(s + " 다만 예외가 있다.", e.Span(0, len(s), s))) == {
        "report",
        "qualification",
    }


def test_broader_is_not_equal_or_sibling():
    assert e.coverage({"부친"}, {"아버지"}) == 1
    assert 0 < e.coverage({"상소"}, {"항소"}) < 1
    assert e.coverage({"항소"}, {"상고"}) == 0
    assert e.coverage(set(), set()) == 0


def test_scoring_does_not_count_unknown_or_neutral():
    from tools.measure658 import evaluate

    assert evaluate({"x": [False, None, True, False]}, [False, True, None, True]) == {
        "x": dict(correct=1, wrong=1, hold=1, unscorable=1)
    }
    with pytest.raises(ValueError):
        evaluate({"x": []}, [False])


def test_conflict_and_integrity():
    assert e.consensus([True, False, True]) is None
    assert e.consensus([None, False]) is False
    assert e.consensus([None, 1]) is None
    q = "검사가 신청한 경우에는 결정할 수 있다."
    body = "【이유】 " + q
    doc = {"k": {"body": body}}
    (c,) = e.shortlist(q, doc, ["k"])
    assert e.inspect(q, c, body).reason
    with pytest.raises(ValueError):
        e.inspect(q, c, body + " ")
    with pytest.raises(ValueError):
        e.shortlist(q, doc, ["k"], 0)
