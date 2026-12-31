import pytest
from law_rag.reasoning.ratio_sections import bind, verify, sections, segments, reasons, readings


def case(text, body=None):
    return dict(
        day="2015-01-01",
        ref="2014도1",
        kind="판결",
        refs="",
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


from law_rag.reasoning.logic_references import Book
from law_rag.reasoning.doctrine_lineage import Timeline
from law_rag.reasoning.ratio_review import Index


def edition(day="2014-01-01", text="현행 규정"):
    return dict(day=day, id=day, rows={"cpa.1.0": dict(text=text, caution=False, items=False)})


def engine(docs, history=None, warnings=None):
    t = Timeline(docs, "2019-01-01", [], warnings or {})
    ed = edition()
    return Index(t, history or [ed], Book(ed, t.day))


Q = "신청이 있는 경우에는 법원은 신청인에게 해당 문서를 송부할 수 있다."
N = Q.replace("있다", "없다")


def test_214_every_rule_checked_even_outside_top_k():
    docs = {"p": case(Q), "n": dict(case(N), ref="2014도2")}
    e = engine(docs)
    for limit in (0, 1, 10):
        results, a = e.inspect(Q, limit=limit)
        assert not results and a["result"] == "counterevidence" and a["matched"] == 2
    for q in [Q, N]:
        results, a = engine({"p": case(Q)}).inspect(q, limit=0)
        assert results[0]["truth"] is (q == Q)
        assert a["accepted"] == 1 and not a["candidates"]


def test_214_temporal_holds_and_changed_law():
    src = {"p": case(Q)}
    for history in (
        [edition("2016-01-01")],
        [edition(), edition("2016-01-01", "개정"), edition("2017-01-01")],
        [edition(), edition(text="다른 내용")],
    ):
        assert not engine(src, history).inspect(Q)[0]
    assert not engine(src, warnings={"2014도1": "2018-01-01"}).inspect(Q)[0]
    assert not engine({"p": dict(case(Q), day="2021-01-01")}).inspect(Q)[0]
    assert not engine({"p": case(Q), "n": dict(case(N), day="2015-02-01")}).inspect(Q)[0]


def test_214_later_distinction_or_unbound_context_blocks_proof():
    later = dict(
        case("대법원 2014도1 판결은 사안이 달라 적용하기에 적절하지 않다."),
        day="2018-01-01",
        ref="2018도2",
    )
    e = engine({"p": case(Q), "new": later})
    assert e.inspect(Q)[1]["blocked"]
    assert engine({"p": case(Q)}).inspect(Q, "기타 조건")[0] == []


def test_214_endpoint_keeps_each_condition_and_its_authority():
    text = "검사가 신청한 경우에는 법원의 별도 결정으로 정해진 처분이 허용된다."
    d = case("[1] 다른 규정이다. [2] " + text, "다른 규정이다. " + text)
    d["articles"] = "[1] 민법 제2조 / [2] 형사소송법 제1조"
    (rule,) = compile_case("p", d)
    assert rule.target == "cpa.1.0" and rule.frame.issue == "terminal"
    assert match(text.replace("허용된다", "허용되지 않는다"), "", rule)[0]["truth"] is False
    assert match(text.replace("경우에는", "경우에만"), "", rule)[0] is None
    assert not list(compile_case("p", dict(d, articles="[1] 형사소송법 제1조 / [2] 민법 제2조")))


def test_214_opposite_summary_without_a_verified_body_only_vetoes():
    opposite = dict(case(N, "원문 대조 불가."), ref="2015도3")
    result, a = engine({"p": case(Q), "other": opposite}).inspect(Q, limit=0)
    assert not result and a["blocked"] == [("other", "opposite_summary")]
    assert not engine({"other": opposite}).inspect(N)[0]


def test_215_locks_checked_before_exam_is_read(monkeypatch, tmp_path):
    from tools import score_ratio215 as grade

    monkeypatch.setattr(grade, "LOCK", tmp_path / "lock")
    (tmp_path / "lock").write_text("{}")
    (tmp_path / "lock215").write_text("{}")
    monkeypatch.setattr(grade, "batch", lambda *_: pytest.fail("premature grading"))
    with pytest.raises(ValueError):
        grade.score(tmp_path, tmp_path)


def test_215_time_and_relative_severity_both_control_scope():
    text = "원판결이 선고한 집행유예가 실효 또는 취소됨이 없이 유예기간이 지난 후에 새로운 형을 정한 재심판결이 선고되었다면 그 재심판결의 형이 원판결의 형보다 중하지 않더라도 불이익변경금지원칙에 반하지 않는다."
    f = proposition(text)
    assert not f.positive
    assert differences(f, proposition(text.replace("지난 후", "지나기 전"))) == ["timing"]
    assert differences(f, proposition(text.replace("중하지 않더라도", "중하더라도"))) == [
        "comparison"
    ]
    assert proposition(text.replace("반하지 않는다", "반한다")).positive


def test_215_charge_requires_every_listed_fact():
    doc = case(
        "공소사실은 심판의 대상과 방어 범위를 특정한다. 특히 포괄일죄에 있어서는 그 일죄의 일부를 구성하는 개개의 행위에 대하여 구체적으로 특정되지 않더라도 그 전체 범행의 시기와 종기 및 방법과 장소 등을 명시하면 그로써 범죄사실은 특정된 것으로 보아야 한다."
    )
    doc["articles"] = "형사소송법 제254조 제4항"
    (r,) = compile_case("p", doc)
    text = "포괄일죄에 대한 공소사실의 기재에 있어서는 그 일죄의 일부를 구성하는 개개의 행위가 구체적으로 특정되지 않으면 그 전체 범행의 시기와 종기 및 방법과 장소 등을 명시하더라도 범죄사실이 특정된 것으로 볼 수 없다."
    assert match(text, "", r)[0]["truth"] is False
    assert match(text.replace("장소", "행위자"), "", r)[0] is None
    assert match(text.replace("구체적으로", "항상 구체적으로"), "", r)[0] is None


def test_215_distinguish_successful_retrieval_from_proof():
    e = engine({"p": case(Q)})
    proofs, a = e.inspect(Q.replace("법원은", "피고인은"))
    assert a["candidates"] and not proofs and a["result"] == "unmatched"
    assert a["candidates"][0]["differences"]["actor"]["missing"] == ["피고인"]


def test_215_published_development_counts():
    from tools.run_ratio215 import LOCK, DATA, read, base, STAGES, code, digest, PIN, HISTORY

    lock = read(LOCK)
    scores = read(DATA / "exam_ratio215_scores.json")
    assert lock["version"] == 215 and lock["role"] == "development"
    assert lock["court"] == PIN and lock["history"] == HISTORY
    assert lock["baseline"] == digest(read(base.LOCK)) and lock["code"] == code()
    assert scores["lock"] == digest(lock)
    assert (
        set(lock["predictions"])
        == set(scores["years"])
        == set(scores["diagnostics"])
        == {"2019", "2020"}
    )
    assert scores["overall"]["210"] == read(DATA / "exam_logic210_scores.json")["overall"]["210"]
    assert scores["transitions"]["210-215"] == dict(added=4, shared=85, lost=0, reversed=0)
    for y, detail in scores["diagnostics"].items():
        d = detail["counts"]
        old, final = (scores["years"][y][s] for s in ["210", "215"])
        assert d["held"] + d["searched"] == d["total"] == old["claims"] - old["confirmed"]
        assert d["searched"] >= d["retrieved"] >= d["rule_in_shortlist"]
        assert d["searched"] >= d["framed"] >= d["aligned"] >= d["confirmed"]
        assert final["confirmed"] - old["confirmed"] == d["confirmed"]
        assert sum(detail["index"]["eligible"].values()) == sum(detail["index"]["groups"].values())
    for stage in STAGES:
        a = scores["overall"][str(stage)]
        gaps = a["unresolved_per_question"]
        assert a["answered"] <= gaps.get("0", 0)
        assert a["questions"] == sum(gaps.values()) == 40
        assert (
            a["claims"] == a["confirmed"] + sum(int(n) * count for n, count in gaps.items()) == 159
        )
        for key in ["confirmed", "correct", "answered", "claims", "questions"]:
            assert a[key] == sum(r[str(stage)][key] for r in scores["years"].values())
    assert a["confirmed"] == a["agreement"]["correct"] == 89
    assert a["correct"] == a["answered"] == 8
