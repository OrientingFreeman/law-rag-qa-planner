import pytest

from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.exam_composite import Split


def task(stem):
    layout = Split("single", tuple("ABCD"), tuple("abcd"), ((True, False, False, False),))
    return Query.parse(stem, layout, dict(day="2020-01-01", claim="예시 명제", context=""))


def test_head_does_not_read_other_claims():
    assert task("옳은 것은? ㄱ. 감정허가장 ㄴ. 다수설") == task("옳은 것은?")
    assert not task("옳은 것은? ㄱ. 가장 좋은 방법").hold
    assert task("가장 옳은 것은?").hold == "relative"
    assert task("통설에 의하여 옳은 것은?").hold == "authority"
    assert (
        task("엄격한 증명의 대상이 되는 것(○)과 그렇지 않은 것(×)을 바르게 연결한 것은?").topic
        == "엄격한 증명의 대상"
    )


def test_query_has_no_exam_or_position_slots():
    a = task("옳은 것은?")
    assert a.key != Query(a.text, a.day, context="추가된 사실").key
    assert a.key != Query(a.text, "2018-01-01").key
    with pytest.raises(TypeError):
        Query("예시 명제", a.day, answer=3)


def test_audit_cannot_silently_reuse_old_votes():
    from tools.audit274 import compare, counts

    hit = dict(claim="k", state="TRUE", proofs=[dict(method="old", ids=["s"], hashes=["h"])])
    unknown = dict(claim="k", state="UNKNOWN", proofs=[])

    def row(c):
        return [dict(checks=[c])]

    prev = dict(
        batch="b",
        year=2020,
        audit=[dict(claim="k", source=dict(stop="scope"))],
        records={"268": row(hit), "independent": row(unknown)},
    )
    new = dict(
        batch="b",
        year=2020,
        audit=[dict(claim="k", stop="missing", routes={})],
        records=row(unknown),
    )
    assert counts(compare(prev, new))["all"]["unresolved"] == 1
    assert unknown["state"] == "UNKNOWN"
    with pytest.raises(ValueError):
        compare(prev, dict(new, records=[]))


def test_plans_do_not_supply_missing_context():
    from law_rag.reasoning.integrated274_routes import plan

    day = "2020-01-01"
    assert plan(Query("사실", day, hold="relative")) == ()
    assert plan(Query("사실", day, context="사례")) == ("application",)
    assert plan(Query("사실", day, topic="엄격한 증명의 대상")) == ("category",)
    assert "enactment" in plan(Query("지문채취", day))
    assert "enactment" not in plan(Query("감정", day))
