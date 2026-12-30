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
