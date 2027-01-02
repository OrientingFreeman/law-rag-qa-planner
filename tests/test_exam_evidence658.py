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
