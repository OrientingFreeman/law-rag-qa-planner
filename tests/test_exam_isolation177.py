import pytest
from law_rag.reasoning.transfer_audit import filtered, overlap, support, anchors, contrast, controls


def test_removing_the_only_support_reopens_the_proposition():
    c = dict(state="TRUE", proofs=[dict(method="local", truth=True)])
    assert filtered(c, lambda p: False)["state"] == "UNKNOWN"
    assert filtered(c, lambda p: True)["state"] == "TRUE"
    assert filtered(dict(c, review=True), lambda p: True)["state"] == "UNKNOWN"
    assert filtered(dict(c, state="CONFLICT"), lambda p: True)["state"] == "UNKNOWN"
    with pytest.raises(ValueError):
        filtered(dict(c, state="FALSE"), lambda p: False)
    assert c["state"] == "TRUE"


def test_topic_evidence_and_near_duplicate_purge_also_removes_siblings():
    a = dict(group=1, topics={"t"}, anchors={"p"}, grams=set("abcdef"), methods={"x"})
    b = dict(group=2, topics={"q"}, anchors={"u"}, grams=set("rstuvw"), methods={"y"})
    assert not overlap(a, b)
    for match in [dict(topics={"t"}), dict(anchors={"p"}), dict(grams=set("abcdeZ"))]:
        c = dict(b, **match)
        assert overlap(c, a)
        assert next(support([a, b, c]))["size"] == 0
    assert next(support([a, b]))["methods"] == ["y"]


def test_same_docket_different_units_and_dates():
    u = dict(day="2020", source="p10", ref="docket", body="판결문")
    data = dict(asof="2020", sources={"x": u, "y": dict(u, source="p11", body="이유")})
    assert anchors(data, ["x"]) & anchors(data, ["y"]) == {"case:docket"}
    with pytest.raises(ValueError):
        anchors(dict(data, asof="2019"), ["x"])


def test_contrasts_are_separate_from_the_development_questions():
    r = contrast(controls())
    assert sum(c["total"] for c in r.values()) == 96
    for arm in ("actor", "missing_condition"):
        assert r[arm]["deferred"] == 24
    assert r["negation"]["correct"] >= 12


def test_ablation_rechecks_entire_proof_path_and_alternatives():
    from tools.run_transfer176 import keep

    p = dict(method="whole_provision", truth=True, ids=["a", "b"])
    log = dict(retrieved=dict(channels=dict(bm25=["a"]), ids=["a", "b"]))
    assert not keep("bm25_10", p, [], log)
    assert keep("expanded", p, [], log)
    assert keep("strict", p, [], log)
    assert not keep("strict_recurring", p, [], log)
    assert not keep("no_curated", dict(p, method="reviewed_reason"), [], log)
    assert not keep("no_specialized", dict(p, method="required_element"), [], log)
    assert keep("neither", p, [], log)


@pytest.mark.parametrize("y", [2017, 2018])
def test_transfer_reserves_both_trials_without_opening_inputs(y):
    from tools.run_transfer176 import reference

    with pytest.raises(ValueError):
        reference(None, None, y)


def test_located_controls_keep_dockets_disjoint_and_whole():
    from tools.run_transfer176 import source_controls

    p = dict(ref="case", kind="whole", day="2019", fragment="피고인은 서류를 제출할 수 있다")
    cert = dict(
        day="2020", verified={"x": [p, p], "y": [dict(p, ref="old", kind="partial")]}, warnings=[]
    )
    assert len(list(source_controls(cert, set()))) == 2
    assert not list(source_controls(cert, {"case"}))


def test_fresh_comparison_requires_located_whole_and_no_unresolved_context():
    from law_rag.reasoning.transfer_audit import new_reading, digest

    text = "검사는 기록을 검토할 수 있다."
    u = dict(body=text, ref="ref", day="2019")
    d = dict(claim=text, context="", asof="2020", sources={"a": u})
    segment = dict(
        kind="whole", unit="a", ref="ref", day="2019", fragment=text, source=digest(text)
    )
    cert = dict(verified={"a": [segment]}, warnings=[])
    assert new_reading(d, ["a"], cert)["verdict"] is True
    assert new_reading(dict(d, context="사안"), ["a"], cert)["verdict"] is None
    assert new_reading(d, ["a"], dict(cert, warnings=["ref"]))["verdict"] is None
    with pytest.raises(ValueError):
        new_reading(dict(d, asof="2018"), ["a"], cert)
    assert (
        new_reading(d, ["a"], dict(verified={"a": [dict(segment, kind="fragment")]}, warnings=[]))[
            "located"
        ]
        == 0
    )


def test_unreported_exception_is_not_assumed_false():
    from law_rag.reasoning.transfer_audit import guard_controls

    r = guard_controls()
    assert r["sources"] == r["parsed"] == 9
    assert r["cases"] == r["structured"] == r["from_text"] == 45
    assert r["overclaim"] == 0
