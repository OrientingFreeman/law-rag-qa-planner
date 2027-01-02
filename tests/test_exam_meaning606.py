import pytest
from law_rag.reasoning.meaning606 import Reader, parse, compare
from law_rag.reasoning.integrated274_core import Query

LINE = "검사가 동의한 경우, 법원은 변경 신청할 수 있다."


def test_semantic_key_preserves_scope():
    a = parse(LINE)
    assert a.scope.direction == "if"
    assert a.scope.subject == ("검사", "법원")
    assert (
        compare(a, parse("검사가 동의한 때에는 법원은 변경 신청을 할 수 있다.")) is True
    )
    assert compare(a, parse(LINE.replace("있다", "없다"))) is False
    for x, y in [
        ("검사", "증인"),
        ("경우", "경우에만"),
        ("신청할 수 있다", "신청해야 한다"),
        ("동의한", "동의하지 않은"),
    ]:
        assert compare(a, parse(LINE.replace(x, y))) is None
    assert parse(
        "형사소송법 제3조 제1항에 따라 7일 이내에 제출해야 한다."
    ).scope.clock == ("7일이내",)


def test_attached_frame_and_material_limits():
    q = Query(LINE.replace("경우,", "때에는"), "2016-03-02")
    d = dict(
        day="2015-01-01",
        key="a",
        ref="a",
        heading="",
        summary="",
        body="【이 유】\n" + LINE,
    )
    r = Reader([d])
    c, trace = r.decide(q)
    p = c["proofs"][0]
    assert c["state"] == "TRUE" and p["frame"] == trace["frame"]
    r.verify(q, p)
    with pytest.raises(ValueError):
        r.verify(q, dict(p, frame="wrong"))
