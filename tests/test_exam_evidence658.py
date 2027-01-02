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
