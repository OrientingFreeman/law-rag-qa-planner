from dataclasses import replace
import pytest
from law_rag.reasoning import grounded640 as g


def test_bound_text():
    t = "조건이면 효과"
    r = g.Reading(g.digest(t), (g.Part(0, 2, True),), (g.Part(5, 7, False),))
    assert r.verify(t).complete
    assert not replace(r, guards=()).complete
    assert not replace(r, effects=(g.Part(5, 7, None),)).complete
    with pytest.raises(ValueError):
        r.verify(t + " ")
    for x in [
        g.Part(-1, 1, True),
        g.Part(1, 20, True),
        g.Part(4, 5, True),
        g.Part(0, 2, 1),
    ]:
        with pytest.raises(ValueError):
            x.quote(t)


def test_law_candidates_are_bound_to_each_sentence():
    t = "신청이 있는 경우에는 할 수 있다. 의견이 있는 경우에는 할 수 없다(선행 판결 참조)."
    rows = list(g.extract_law(t))
    assert len(rows) == 2
    assert [x.effects[0].sign for x in rows] == [True, False]
    assert all(x.verify(t) for x in rows)
    assert "참조" not in rows[-1].effects[0].quote(t)
    assert not list(g.extract_law("단순한 사정의 나열이다."))


def test_topic_is_not_a_premise():
    t = "법원의 명령은 유효하다."
    (row,) = g.extract_claim(t)
    assert "topic_only" in row.issues and not row.complete
    s = "신청이 있는 경우 이는 위반이 있는 경우에 해당하지 않는다."
    (row,) = g.extract_claim(s)
    assert row.effects[0].quote(s).startswith("이는")
    assert not list(g.extract_claim(t + " " + t))


def test_ties_and_missing_evidence():
    t = "사건 기록 사건"
    p = g.Part(0, 2, True)
    x = g.Part(6, 8, True)
    (match,) = g.align((p,), t, (x, p), t)
    assert match.ambiguous and match.evidence is None
    (match,) = g.align((p,), t, (), t)
    assert not match.ambiguous and match.evidence is None
    assert g.similarity("사건", "사건") > g.similarity("사건", "사건기록") > 0


@pytest.mark.parametrize(
    "a,b,reason",
    [
        ("부모의청구", "아버지의청구", "role"),
        ("제1심", "제2심", "time"),
        ("제2조", "제3조", "article"),
        ("할수있다", "해야한다", "modality"),
        ("경우에만", "경우에는", "scope"),
        ("인정하지않을수없다", "인정한다", "nested"),
    ],
)
def test_veto(a, b, reason):
    assert reason in g.barriers(a, b)
    assert reason in g.barriers(b, a)


def test_bidirectional_nli_is_only_a_hint():
    from types import SimpleNamespace

    p = g.Part(0, 2, None)
    a = g.Alignment(p, p, 1)
    rows = [(a, "검사", "법원")]
    model = SimpleNamespace(
        predict=lambda jobs: [{"label": "entailment"}, {"label": "neutral"}]
    )
    assert list(g.inspect_links(model, rows)) == ["unknown"]
    model.predict = lambda jobs: [{"label": "entailment"}] * 2
    assert list(g.inspect_links(model, rows)) == ["entailment"]
    assert g.review(*rows[0]) == ("role",)


def test_single_proposition_comparison():
    t = "검사가 청구한 경우 법원은 심리할 수 있다."
    assert g.decide(t, t).value is True
    assert g.decide(t.replace("있다", "없다"), t).value is False
    assert g.decide(t.replace("검사", "증인"), t).value is None
    assert g.decide(t, t + " " + t.replace("있다", "없다")).value is None
    assert g.decide(t.replace("심리", "진행"), t).value is None
    assert g.decide(t.replace("경우", "경우에만"), t).value is None


def test_no_invisible_tail_or_stale_proof():
    s = "검사가 청구한 경우 법원은 심리할 수 있다."
    c = g.prove(s, s)
    assert c and g.replay(c, s, s)
    assert not g.replay(replace(c, value=False), s, s)
    assert not g.replay(c, s, s + " ")
    assert not g.replay(replace(c, law=replace(c.law, guards=())), s, s)
    for suffix in [
        " 이후 판결이 취소되었다.",
        " 다른 결론은 없다.",
        " 다만 예외가 있다.",
    ]:
        assert g.prove(s, s + suffix) is None
        assert g.prove(s + suffix, s) is None
    assert g.prove(s, "“" + s + "”라는 주장이 기각되었다.") is None


def test_pool_is_order_independent_and_conflicts_hold():
    q = "검사가 신청한 경우 법원은 승인할 수 있다."
    opposite = q.replace("있다", "없다")
    assert g.search(q, [q, q])[0].value is True
    assert not g.search(q, [opposite, q])
    assert not g.search(q, [q, opposite])
    assert not g.search(q, [])


def test_anchors_are_review_only_and_do_not_assign_polarity():
    q = "기한 안에 접수한 서면은 허용된다."
    s = "기한안에 접수한 서면은 허용되지 않는다."
    review = g.review_pairs(q, s)
    assert review["status"].value is None and review["anchors"]
    for a in review["anchors"]:
        assert g.form(a.claim, q) == g.form(a.law, s)
        assert a.claim.sign is None and a.law.sign is None
    assert not list(g.anchors("", ""))
    assert not list(g.anchors("가" * 3000, "가" * 3000))


def test_only_manual_pair_can_use_human_concepts():
    from tools.measure640 import experiment

    q = "긴급할 때 심리한다."
    s = "긴급하면 재판한다."

    def reading(t):
        return g.Reading(
            g.digest(t),
            (g.Part(0, 2, True, "긴급"),),
            (g.Part(6, len(t), True, "심리"),),
        )

    arms = experiment(q, reading(q), s, reading(s))
    assert arms["manual_both"].value is True
    assert arms["boundaries_only"].value is None
    assert arms["automatic"] == g.decide(q, s)


def test_measured_coverage_is_not_accuracy():
    import json
    from tools.direct_exam_probe import DATA

    result = json.loads((DATA / "exam_grounded640.json").read_bytes())
    assert len(result["seal"]) == 64
    for score in result["arms"].values():
        assert score["correct"] + score["incorrect"] + score["abstained"] == 17
        assert sum(score["reasons"].values()) == 17
    assert result["arms"]["manual_both"]["correct"] == 11
    years = result["development"]
    assert set(years) == {"2014", "2019", "2020"}
    assert sum(v["total"] for v in years.values()) == 243
    assert sum(v["both_candidate"] for v in years.values()) == 184
    assert sum(v["abstained"] for v in years.values()) == 243
    a = result["analysis"]
    assert (
        sum(a["model"]["manual"].values())
        == a["links"]["effects_linked"] + a["links"]["guards_linked"]
    )
    assert a["localization"]["guards"] == a["links"]["guards_available"]
    assert a["localization"]["effects"] == a["links"]["effects_available"]
