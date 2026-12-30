from dataclasses import replace
import pytest
from law_rag.reasoning.doctrine_frames import extract, verify, common_principles

TEXT = "신청이 있는 경우에는 법원은 지체 없이 신청인에게 결정문을 교부해야 한다."


def doc(text=TEXT, ref="2015도1", day="2016-01-01", **kwargs):
    d = dict(
        ref=ref,
        day=day,
        kind="판결",
        body="【이유】" + text,
        summary=text,
        refs="",
        articles="",
        issue="",
    )
    return d | kwargs


def test_191_raw_binding_and_material_scope():
    (x,) = extract("p1", doc())
    assert x.guards and x.standalone and x.mode == "의무"
    assert verify(x, doc())["id"] == x.key
    for invalid in [replace(x, text=x.effect), replace(x, guards=()), replace(x, day="1991-01-01")]:
        with pytest.raises(ValueError):
            verify(invalid, doc())
    assert not list(extract("p2", doc(body="【이유】" + TEXT + TEXT)))
    for suffix in (" 반대의견", " 보충의견"):
        assert not list(extract("p2", doc(body="【이유】" + TEXT + suffix)))
    assert not list(extract("p3", doc("이 사건에서 " + TEXT)))


def test_191_recurring_dockets_and_exceptions():
    (a,) = extract("p1", doc())
    (b,) = extract("p2", doc(ref="2016도2"))
    (c,) = extract("p3", doc(TEXT.replace("있는", "없는"), ref="2017도3"))
    assert not common_principles([a, a, c])
    assert list(common_principles([a, b, c]).values()) == [["2015도1", "2016도2"]]
    x = list(
        extract(
            "p4",
            doc(TEXT + " 다만, 동의가 없는 경우에는 법원은 신청인에게 관련 기록을 교부할 수 없다."),
        )
    )
    assert len(x) == 2 and not any(p.standalone for p in x) and x[1].exceptions


from law_rag.reasoning.doctrine_lineage import Timeline


def edition(day, text):
    return dict(id=day, day=day, rows={"cpa.1.1": dict(text=text)})


def test_192_no_future_veto_or_link_and_no_majority_vote():
    docs = {
        "a": doc(),
        "b": doc(
            ref="2018도2", day="2018-11-22", body="2015도1 판결은 사안이 달라 적용되지 않는다."
        ),
        "c": doc(
            ref="2021도2", day="2021-01-01", kind="전원합의체 판결", body="2015도1 판결을 변경한다."
        ),
    }
    versions = [edition("2015-01-01", "x"), edition("2017-11-10", "x")]
    old = Timeline(docs, "2019-01-01", versions, {"2015도1": "2021-01-01"})
    assert old.neighbors["a"] == {"b"} and old.edges[0][4] == "distinguished"
    assert old.bridge("a", "cpa.1.1")
    new = Timeline(docs, "2021-01-01", versions, {})
    assert new.edges[-1][4:6] == ("change_review", "plenary")
    assert not new.bridge("a", "cpa.1.1")
    assert not Timeline(docs, "2019-01-01", versions + [edition("2017-01-01", "y")], {}).bridge(
        "a", "cpa.1.1"
    )
    assert not Timeline(docs, "2019-01-01", versions[1:], {}).bridge("a", "cpa.1.1")
    assert not Timeline({**docs, "dup": doc()}, "2019-01-01", versions, {}).bridge("a", "cpa.1.1")
