import pytest
from tools import measure708 as study


def test_no_incomplete_baseline():
    with pytest.raises(ValueError):
        study.baseline([])


from law_rag.reasoning import structure708 as st


def test_order():
    assert st.route("주문과 같이 판결한다.") == "order"
    assert st.route("절차를 개시한다.") != "order"


def test_positions():
    t = "가 (나 ‘라’)  다."
    v = st.surface(t)
    assert "나" not in v.flat and v.original(0, 1) == (0, 1)
    assert t[slice(*v.original(len(v.flat) - 2, len(v.flat) - 1))] == "다"
    assert st.surface("[(])") is None
    with pytest.raises(ValueError):
        v.original(2, 1)


def test_topic_is_not_a_guard():
    assert not st.segments("신청인은 제출할 수 있다.", "rules")["guards"]
    assert not st.segments("‘사정이 있는 경우’ 제출할 수 있다.", "rules")["guards"]


def test_reason_has_no_proof_status():
    t = "기한이 지났으므로 신청을 허용할 수 없다."
    assert st.segments(t, "rules", support=True)["guards"]
    assert not st.segments(t, "rules")["guards"]


def test_iou():
    assert study.iou((1, 4), (0, 6)) == 0.5
    assert study.iou((0, 2), (2, 4)) == 0


def test_split_protects_nested_and_numeric():
    t = "10,000원(단, 예외), 다른 것"
    assert len(list(st.split(t, 0, len(t)))) == 2


def test_citation_does_not_shift_text():
    t = " 따라서 신청을 허용한다(관련 결정 참조)."
    assert t[slice(*st.trim(t, 0, len(t)))] == "신청을 허용한다"


def test_temporal_marker_needs_modifier():
    assert list(st.boundaries([("후", "NNG", 0, 1)])) == []
    assert list(st.boundaries([("는", "ETM", 1, 2), ("때", "NNB", 3, 4)])) == [4]


def test_alignment_rejects_ties():
    assert st.mutual("접수", "접수접수", [(0, 2)], [(0, 2), (2, 4)]) == []
    assert st.mutual("접수", "접수", [(0, 2)], [(0, 2)]) == [((0, 2), (0, 2))]


def test_short_formula_does_not_activate():
    assert not st.supported("할 수 없다.", "신청할 수 없다.")
    assert st.supported(
        "해당 기관이 절차를 진행할 수 있다.", "해당 기관이 절차를 진행할 수 있다."
    )


def test_citation_stop():
    body = "【이유】 신청은 허용되지 않는다(선행 판결 참조). 제출이 가능하다 . 반대의견 별도 검토가 필요하다."
    spans = list(st.passages(body))
    assert spans and spans[0].text.endswith("참조).")
    assert all("별도" not in p.text for p in spans)


def test_bounded_passages():
    for n, expected in [(700, 1), (1100, 0)]:
        t = "【이유】 " + "가" * n + "라고 한다."
        assert len(list(st.passages(t))) == expected


def test_identity_requires_complete_exact_text_and_source():
    q = "본인이 신청한 경우 서면을 제출할 수 있다."
    doc = {"key": "a", "body": "【이유】 " + q}
    p = st.identify(q, doc, 5)
    assert p and p.replay(q, doc)
    assert not p.replay(q.replace("있다", "없다"), doc)
    assert not p.replay(q, dict(doc, key="b"))
    assert not st.identify(q, dict(doc, body=doc["body"] + " 다만 예외가 있다."), 5)


def test_no_unsupported_promotion():
    assert (
        st.identify(
            "명제가 완전히 일치해야 한다.",
            dict(key="k", body="명제가 완전히 일치해야 한다."),
            0,
        )
        is None
    )
    assert not st.clean("", [{"flags": ["report"]}])


def test_full_ledger():
    import json

    ledger = json.loads((study.DATA / "exam_structure708.json").read_bytes())
    assert list(ledger) == list(map(str, range(659, 709)))
    assert sum(ledger["659"].values()) == 2280
    assert sum(v["pairs"] for v in ledger["660"].values()) == 938
    for k in ("dev", "check"):
        d = ledger["706"][k]
        assert d["unique"] == ledger["660"][k]["texts"]
        assert (
            d["unresolved"] + d["rationale_only"] + d["explicit"]
            == d["topic"] + d["other"]
        )
    assert ledger["700"]["scores"]["before"] == dict(correct=49, wrong=15, hold=179)
    for arm in ledger["700"]["scores"].values():
        assert sum(arm.values()) == 243
    assert sum(ledger["701"]["transitions"].values()) == 243
    assert ledger["708"] == study.verdict(
        *(ledger[k] for k in ("700", "707", "703", "705"))
    )
    assert ledger["708"]["status"] == "retain"
    assert not ledger["705"]["accepted"]


def test_replay_is_not_sufficient_for_approval():
    d = study.verdict(
        {"scores": {"after": {}}},
        {"scores": {"reader630": {}, "with_identity": {"correct": 1}}},
        {"replayed": 1},
        {"valid": 1, "accepted": 0},
    )
    assert d == dict(blockers=[], status="needs_review")
