from dataclasses import replace
from types import SimpleNamespace
import pytest
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_doctrine import parts, extract_unit, reasons


def case(text, k="p1.1", day="2018-01-01"):
    return Unit(k, "17도13", "제출 가능 여부", text, k.split(".")[0], day, "precedent_review")


def law(text, key="cpa.1.1"):
    return Unit(key, key.split(".")[1], "기록", text, "l12", "2017-01-01", "new")


def context(*units):
    sources = {u.key: u for u in units}
    return SimpleNamespace(
        engine=SimpleNamespace(sources=sources, day="2020-01-01", changed=set()),
        units={u.key: u for u in units if not u.case},
    )


def test_located_principle_and_facts():
    u = case(
        "형사소송법 제12조에 따라 신청이 있는 때에는 법원은 기록을 교부해야 한다. 이 사건에서 원심은 기각하였다."
    )
    t, a, b = extract_unit(u)
    assert (t.kind, a.kind, b.kind) == ("issue", "principle", "application")
    assert a.laws == (("12", ""),) and a.condition and a.resolve(u).endswith("한다.")
    with pytest.raises(ValueError):
        a.resolve(replace(u, text=u.text + "단서"))
    with pytest.raises(ValueError):
        replace(a, start=3).resolve(u)


def test_exception_cannot_be_detached():
    u = case("검사는 사건기록을 보존해야 한다. 다만 특별한 사정이 있는 경우에는 그러하지 아니하다.")
    assert all(s.kind == "dependent" for s in parts(u))
    assert list(parts(case("반대의견으로는 검사는 기록을 제출할 수 있다.")))[0].kind == "review"


def test_reasons_locators_only():
    d = dict(
        facts=[dict(start=1, end=3, paragraph=2, text="갑을", kind="record")], reason_digest="pin"
    )
    (row,) = reasons(d)
    assert "text" not in row and row["source"] == "pin"
    d["facts"][0]["end"] = 9
    assert not list(reasons(d))
