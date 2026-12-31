import pytest
from law_rag.reasoning.ratio_sections import bind, verify, sections, segments, reasons, readings


def case(text, body=None):
    return dict(
        day="2015-01-01",
        ref="2014도1",
        kind="판결",
        summary=text,
        body="【이 유】" + (body or text),
        articles="형사소송법 제1조",
    )


def test_211_sections_and_reason_offsets():
    d = case(
        "표제",
        "기록에 의하면 피고인은 신청을 하였다. 신청이 있는 경우에는 송부해야 한다. 이 사건 원심의 판단은 옳다.",
    )
    spans = list(segments(d["body"]))
    assert [p.kind for p in spans] == ["facts", "rule", "application"]
    assert "원심" in d["body"][spans[-1].start : spans[-1].end]
    assert list(sections("［1］갑 [2]을")) == [(1, "갑"), (2, "을")]
    assert not list(sections("[1]갑 [1]을"))
    assert reasons(dict(d, kind="전원합의체")) is None


def test_211_require_unique_grounding_and_full_conclusion():
    text = "검사가 신청한 경우에는 법원은 지체 없이 신청인에게 해당 기록을 송부해야 한다."
    d = case(text)
    p = readings(text)
    item = bind("p", d, 0, p, p, reasons(d))
    assert verify(item, d)["ref"] == d["ref"]
    with pytest.raises(ValueError):
        verify(item, dict(d, body=d["body"] + " 추가"))
    assert bind("p", d, 0, p, p, reasons(d) * 2) is None
    assert bind("p", d, 0, p, p, reasons(d) + "고 볼 수 없다") is None


from dataclasses import replace
from law_rag.reasoning.ratio_scope import compile_case, verify_rule, frame


def test_212_scope_requires_a_full_source_and_a_unique_article():
    text = "신청이 있는 경우에는 법원은 신청인에게 해당 문서를 송부할 수 있다."
    doc = case(text)
    (r,) = compile_case("p", doc)
    assert r.target == "cpa.1.0" and r.frame.positive and verify_rule(r, doc)
    with pytest.raises(ValueError):
        verify_rule(replace(r, frame=replace(r.frame, positive=False)), doc)
    assert not list(compile_case("p", dict(doc, articles="형사소송법 제1조, 제2조")))
    assert not list(compile_case("p", case("이 사건에서 " + text)))
    assert not list(compile_case("p", case(text, "원심은 " + text[:-1] + "고 주장하였다.")))
    with pytest.raises(ValueError):
        frame("x", True, actor="")
