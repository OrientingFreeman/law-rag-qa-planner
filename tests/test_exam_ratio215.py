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


from law_rag.reasoning.ratio_match import compare_features, match, proposition, differences


def test_213_aligned_signs_and_independent_parties():
    s = "신청이 있는 경우에는 법원은 신청인에게 해당 문서를 송부할 수 있다."
    (rule,) = compile_case("p", case(s))
    assert match(s, "", rule)[0]["truth"]
    assert match(s.replace("있다", "없다"), "", rule)[0]["truth"] is False
    assert match(s, "갑이 신청하였다.", rule)[0] is None
    for a, b in [
        ("신청이", "동의가"),
        ("있는", "없는"),
        ("법원", "검사"),
        ("문서", "기록"),
        ("할 수 있다", "하여야 한다"),
    ]:
        assert match(s.replace(a, b), "", rule)[0] is None
    d = compare_features(
        "항소심에서 검사가 구속을 신청한 다음날", "상고심에서 피고인이 보석을 신청한 경우에도"
    )
    assert set(d) == {"actor", "phase", "object", "time", "limit"}


def test_213_inquiry_and_permission_do_not_imply_duty():
    q = "피고인이 청각장애인인 경우 법원은 장애의 정도 등을 확인한 다음 권리보호를 위하여 필요하다고 인정하는 때에는 피고인의 명시적 의사에 반하지 않는 범위 내에서 국선변호인을 선정해야 한다."
    f = proposition(q)
    assert f.positive and not proposition(q.replace("해야 한다", "할 의무가 없다")).positive
    assert differences(f, proposition(q.replace("청각", "시각"))) == ["person"]
    assert differences(f, proposition(q.replace("법원은", "검사는"))) != []
    assert differences(f, proposition(q.replace("해야 한다", "할 수 있다"))) != []
    assert differences(f, proposition(q.replace("반하지 않는", "반하는"))) != []


def test_213_appeal_duration_and_direction():
    q = "피고인만이 항소한 사건에서 항소심이 제1심과 동일한 형을 선고하면서 제1심에서 정한 자격제한 기간보다 더 긴 자격제한 명령을 부가한 것은 불이익변경금지 원칙에 반한다."
    f = proposition(q)
    assert f.positive and differences(f, proposition(q.replace("더 긴", "더 짧은"))) == ["duration"]
    assert differences(f, proposition(q.replace("피고인만", "검사만"))) == ["actor"]
    assert differences(f, proposition(q.replace("항소심", "상고심"))) == ["phase"]
    assert differences(f, proposition(q.replace("동일한", "낮은"))) != []
