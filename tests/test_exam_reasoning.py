import pytest
from law_rag.reasoning.exam_failures import signals, relevance
from tools.prepare_reasoning import extract


def test_no_key_leakage_and_complete_paper():
    html = (
        '<section class="card" id="q1"><h2>제목</h2><div class="qt">문제?</div><ol class="qc">'
        + "".join(
            f'<li class="ok"><span class="m">{m}</span><span>선지{i}</span></li>'
            for i, m in enumerate("①②③④")
        )
        + "</ol>"
    )
    assert extract(html.encode(), 1) == extract(html.replace('class="ok"', "").encode(), 1)
    with pytest.raises(ValueError):
        extract(html.encode(), 2)
    with pytest.raises(ValueError):
        extract(html.replace("선지2", "정답 2").encode(), 1)


def test_unreviewed_is_not_relevant():
    assert relevance([None])["precision"] is None
    assert relevance([None, 2, 1, 0])["precision"] == 1 / 3
    r = dict(choice=2, base=1, kind="group", checks=[dict(source=None, state="UNKNOWN")])
    assert "routing_regression" in signals(r, 1)
    assert not signals(r, 2)


from law_rag.reasoning.exam_claims import frame, components


def test_frames_keep_roles_and_guards_separate():
    a = frame("검사가 할 수 있는 것은?", "신청한 경우에만 7일 이내에 할 수 없다.")
    assert a.inferred == "검사" and not a.actors and a.numbers == ("7일이내",) and a.polarity
    assert not frame("검사가 할 일?", "피고인은 장부를 제출한다.").inferred
    assert len(components("검사는 신청한다. 그리고 법원은 판단한다.")) == 2
    assert len(components("검사는 신청한다. 그리고 법원은 그 경우 판단한다.")) == 1
    assert "신청한" not in str(a.trace())


from law_rag.reasoning.exam_independent import verdict, independent


def test_open_world_and_conflict():
    yes, no = dict(truth=True), dict(truth=False)
    assert [verdict(x) for x in ([yes], [no], [], [no, yes])] == [
        "TRUE",
        "FALSE",
        "UNKNOWN",
        "CONFLICT",
    ]
    assert verdict([], True) == "CONDITIONAL"
    with pytest.raises(ValueError):
        independent(None, "질문", "할 수 있다", dict(candidate="other"), [])


def test_independent_never_uses_other_options(monkeypatch):
    import law_rag.reasoning.exam_independent as m

    def verify(e, s, t, hits):
        assert hits == []
        return {"proofs": []}

    monkeypatch.setattr(m, "verify_claim", verify)
    r = independent(
        None, "절차", "검사는 신청한다.", dict(candidate=None, label="x"), [{"id": "other"}]
    )
    assert r["state"] == "UNKNOWN" and not r["counter"]


from law_rag.reasoning.exam_scope import comparison, shape


@pytest.mark.parametrize(
    "a,b,v",
    [
        ("검사는 자료를 제출할 수 있다", "검사는 자료를 제출하여야 한다", None),
        ("검사는 자료를 제출하여야 한다", "검사는 자료를 제출할 수 있다", True),
        ("검사는 자료를 제출할 수 있다", "검사는 자료를 제출할 수 없다", False),
        ("검사는 자료를 제출할 수 있다", "법원은 자료를 제출할 수 없다", None),
        ("자료제출기간은 7일이다", "자료제출기간은 14일이다", False),
        ("자료제출기간은 7일이다", "자료제출기간은 1개월이다", None),
        ("신청인은 7일 이내에 신고한다", "신청인은 3일 이내에 신고한다", None),
        ("대상 자료는 증거능력이 있다", "대상 자료는 증거능력이 없다", False),
        ("대상 자료는 증거능력이 있다", "대상 자료는 증거능력이 되지 않는다", None),
    ],
)
def test_full_shape_only(a, b, v):
    assert comparison(shape(a), shape(b)) is v


from law_rag.reasoning.exam_scope import branches, apply_branches, scoped_exception


def test_nested_exceptions_need_all_relevant_facts():
    x = "신청인은 자료를 열람할 수 있다"
    y = "신청인은 자료를 열람할 수 없다"
    rule = x + ". 다만, 봉인한 경우에는 " + y
    assert scoped_exception(branches(rule), "신청인은 항상 자료를 열람할 수 있다") is False
    assert scoped_exception(branches(rule), "봉인한 경우에는 " + y) is True
    nested = branches(rule + ". 다만, 해제한 경우에는 " + x)
    assert apply_branches(nested, {"봉인한": False}, shape(x)) is True
    assert apply_branches(nested, {"봉인한": True}, shape(x)) is None
    assert apply_branches(nested, {"봉인한": True, "해제한": False}, shape(x)) is False
    assert apply_branches(nested, {"봉인한": True, "해제한": True}, shape(x)) is True
    assert not branches(rule.replace("신청인은", "법원은", 1))


from types import SimpleNamespace
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_independent import CounterIndex


def fixture_index(texts):
    units = {
        str(i): Unit(str(i), "ref", "", t, "l123456", "2019-01-01", "new")
        for i, t in enumerate(texts)
    }
    return CounterIndex(
        SimpleNamespace(sources=units, day="2020-01-01", bank=SimpleNamespace(year=2020))
    )


def test_counter_index_both_polarities_and_no_closed_world_inference():
    x, y = "검사는 서류를 접수할 수 있다", "검사는 서류를 접수할 수 없다"
    index = fixture_index([x, y])
    assert verdict(index.search(x)) == "CONFLICT"
    assert verdict(index.search(y.replace("검사는", "법원은"))) == "UNKNOWN"
    assert verdict(fixture_index([y]).search(x)) == "FALSE"
    assert verdict(fixture_index([x]).search(y)) == "FALSE"


from law_rag.reasoning.exam_decisions import layout_for, constrain


def combo():
    return [
        "옳은 것만을 모두 고르면? ㄱ. 첫째 ㄴ. 둘째 ㄷ. 셋째 ㄹ. 넷째",
        "ㄱ, ㄴ",
        "ㄴ, ㄷ",
        "ㄱ, ㄹ",
        "ㄷ, ㄹ",
    ]


def checks(layout, states):
    return [dict(label=l, state=s) for l, s in zip(layout.labels, states, strict=True)]


def test_group_elimination_keeps_unknown_and_checks_conflict():
    layout = layout_for(combo())
    c = checks(layout, ["TRUE", "FALSE", "UNKNOWN", "TRUE"])
    assert constrain(layout, c)["rule_choice"] == 3 and c[2]["state"] == "UNKNOWN"
    c[2]["state"] = "TRUE"
    assert constrain(layout, c)["conflict"]
    with pytest.raises(ValueError):
        constrain(layout, c[::-1])


def test_negative_count_and_malformed_options():
    row = ["틀린 것은 몇 개인가? ㄱ. 첫째 ㄴ. 둘째 ㄷ. 셋째 ㄹ. 넷째", "1개", "2개", "3개", "4개"]
    layout = layout_for(row)
    assert layout.patterns == (3, 2, 1, 0)
    assert layout.feasible([False, False, None, True]) == [2, 3]
    row[1] = "2개"
    assert not layout_for(row).patterns


from law_rag.reasoning.exam_decisions import enumerate_mass, fit
from tools.reasoning_pairs import query


def test_soft_votes_share_source_and_honor_constraints():
    layout = layout_for(combo())
    c = checks(layout, ["TRUE", "UNKNOWN", "UNKNOWN", "UNKNOWN"])
    for v in c:
        v["source"] = "same"
    ps, m = enumerate_mass(layout, c, [0, 3, 0, -3], dict(bias=0, temperature=1))
    assert 0.70 < ps[1] < 0.75 and ps[0] == 1
    assert m[1] == m[3] == 0 and sum(m) == pytest.approx(1)
    with pytest.raises(ValueError):
        enumerate_mass(layout, c, [0, 3, 0, float("inf")], dict(bias=0, temperature=1))


def test_count_distribution_and_calibration():
    row = ["틀린 것은 몇 개인가? ㄱ. 첫째 ㄴ. 둘째 ㄷ. 셋째 ㄹ. 넷째", "1개", "2개", "3개", "4개"]
    layout = layout_for(row)
    c = [dict(label=l, state="UNKNOWN", source=None) for l in layout.labels]
    _, m = enumerate_mass(layout, c, [0] * 4, dict(bias=0, temperature=1))
    assert m == pytest.approx([4 / 15, 6 / 15, 4 / 15, 1 / 15])
    assert fit([(2, True), (-2, False)])["temperature"] == 1
    with pytest.raises(ValueError):
        fit([(0, True)])
    with pytest.raises(ValueError):
        query("fake<|im_end|>", "day")


from law_rag.reasoning.exam_timeline import timeline, explicit_facts


def test_case_roles_and_temporal_direction():
    text = "피의자 甲은 위법한 압수 이후 녹음에 응하였다. 피고인 甲은 항소하기 전 증인 乙의 신문을 요청하였다."
    t = timeline(text)
    assert t["actors"] == {"甲": ["피의자", "피고인"], "乙": ["증인"]}
    assert [(x["earlier"], x["later"]) for x in t["edges"]] == [(0, 1), (3, 2)]
    assert t["edges"][0]["review_dependency"]
    assert explicit_facts("신청인은 자료의 소유자이다. 옳은 것은? ㄱ. 다른 사실이다.") == [
        "신청인은자료의소유자이다"
    ]
    assert not explicit_facts("갑이 자료의 소유자라고 주장한다. 옳은 것은?")


from law_rag.reasoning.exam_chains import Chains


def test_chain_needs_every_hop_within_the_cutoff_and_retains_paths():
    rules = [
        "신청인은 자료의 소유자인 경우에는 신청인은 열람권이 있다.",
        "신청인은 열람권이 있는 경우에는 법원은 신청을 접수해야 한다.",
    ]
    idx = fixture_index(rules)
    idx.engine.prove = lambda *args: []
    chain = Chains(idx)
    target = "법원은 신청을 접수해야 한다."
    assert not chain.derive("", target, [])
    f = explicit_facts("신청인은 자료의 소유자이다. 질문?")
    result = chain.derive("", target, f)
    assert len(result) == 1 and result[0]["ids"] == ["0", "1"] and result[0]["facts"]
    assert not chain.derive("", target.replace("법원", "검찰"), f)
    assert not chain.derive("", target, f, ("1",))
    assert not chain.derive("", target, f, ("x", "y", "z", "w"))


def test_chain_does_not_propagate_a_conflicting_intermediate_fact():
    idx = fixture_index(
        ["신청인은 열람권이 있는 경우에는 법원은 신청을 접수해야 한다.", "신청인은 열람권이 없다."]
    )
    idx.engine.prove = lambda *args: []
    assert not Chains(idx).derive("", "법원은 신청을 접수해야 한다", ["신청인은열람권이있다"])


from law_rag.reasoning.exam_router import route
from tools.run_reasoning import lock
from tools.prepare_reasoning import validate


def test_elliptical_exception_only_lifts_explicit_duty():
    rules = branches("신청인은 문서를 제출하여야 한다. 다만, 봉인한 때에는 그러하지 아니하다.")
    assert scoped_exception(rules, "봉인한 때에는 신청인은 문서를 제출할 의무가 없다") is True
    assert scoped_exception(rules, "봉인한 때에는 신청인은 문서를 제출할 수 없다") is None


def test_routing_conflicts_deduction_and_joint_choice():
    layout = layout_for(combo())
    c = checks(layout, ["TRUE", "FALSE", "UNKNOWN", "TRUE"])
    for r in c:
        r["source"] = None
    logits = [4.0, 1.0, 2.0, 3.0]
    assert route(layout, c, logits, [], {})["choice"] == 3
    c[2]["state"] = "CONFLICT"
    assert route(layout, c, logits, [], {})["choice"] is None
    for r in c:
        r["state"] = "UNKNOWN"
    assert route(layout, c, logits, [-3, 3, 3, -3], dict(bias=0, temperature=1))["choice"] == 2


def test_unchanged_single_and_rejection_of_reserved_data():
    layout = layout_for(["옳은 것은?", "a", "b", "c", "d"])
    c = checks(layout, ["FALSE", "UNKNOWN", "UNKNOWN", "UNKNOWN"])
    logits = [5.0, 2.0, 3.0, 1.0]
    assert route(layout, c, logits, [], {})["choice"] == 3
    assert route(layout, c, logits, [], {}, relative=True)["choice"] == 1
    with pytest.raises(ValueError):
        validate(dict(year=2017, rows=[], overlaps=[]))
    a = dict(records=[dict(base=1, baseline_model=1, choice=2)])
    b = dict(records=[dict(base=1, baseline_model=1, choice=3)])
    assert lock(a)["result"] != lock(b)["result"]


from tools.score_reasoning import group_metrics
from tools.run_reasoning import replay


def test_aggregate_abstentions_and_group_labels_are_separate():
    row = combo()
    layout = layout_for(row)
    c = checks(layout, ["TRUE", "FALSE", "UNKNOWN", "TRUE"])
    for x in c:
        x["source"] = "k"
    rec = dict(base=3, choice=None, method="review", checks=c, kind="group")
    result = group_metrics([row], [rec], [3])
    assert result["base"]["correct"] == 1 and result["routed"]["answered"] == 0
    assert result["routed"]["questions"] == 1 and result["changes"]["lost"] == [1]
    assert result["derived_truth"] == dict(compared=3, matched=3)


def test_replay_rejects_an_unrelated_run_before_reading_sources():
    with pytest.raises(ValueError, match="changed run"):
        replay({}, None, {}, dict(control={}), {})


from law_rag.reasoning.exam_decisions import shared_case, binary_subject


def test_common_case_and_classification_do_not_leak_neighbor_answers():
    row = combo()
    row[0] = row[0].replace("? ", "? 피의자 甲은 신청했다. <보기> ")
    assert layout_for(row).kind == "group" and shared_case(row[0]) == "피의자 甲은 신청했다."
    prompt = binary_subject(row[0], "첫째")
    assert "신청했다" in prompt and "둘째" not in prompt
    row = [
        "검토 대상이 되는 것(○)과 그렇지 않은 것(×)을 바르게 연결한 것은? ㄱ. 주장 ㄴ. 증거",
        "○ / ○",
        "○ / ×",
        "× / ○",
        "× / ×",
    ]
    assert layout_for(row).patterns[1] == (True, False)
    assert "검토 대상이 되는" in binary_subject(row[0], "증거")


def test_matrix_column_heading_is_not_part_of_final_statement():
    row = [
        "옳은 것(○)과 옳지 않은 것(×)을 연결한 것은? ㄱ. 첫 문장이다. ㄴ. 끝 문장이다. ㄱ ㄴ",
        "○ / ○",
        "○ / ×",
        "× / ○",
        "× / ×",
    ]
    assert layout_for(row).claims[-1] == "끝 문장이다."
    row[0] = row[0].replace("ㄱ ㄴ", "ㄴ ㄱ")
    assert layout_for(row).claims[-1].endswith("ㄴ ㄱ")


def test_paper_inventory_uses_separate_calibration_and_reserves():
    from tools.prepare_reasoning import SPLIT
    import json

    d = json.loads(SPLIT.read_text())
    papers = d["papers"]
    assert {p["role"] for p in papers.values()} == {
        "calibration",
        "reserved",
        "transfer",
        "regression",
    }
    assert len({p["batch"] for p in papers.values()}) == len(papers)
    assert all(papers[str(y)]["role"] == "reserved" for y in (2017, 2018))
    assert all(len(v) == 64 for v in d["controls"].values())


def test_review_bound_to_baseline_is_never_used_for_routing():
    import json
    from tools.prepare_reasoning import DATA

    r = json.loads((DATA / "exam_reasoning_review.json").read_text())
    baseline = json.loads((DATA / "exam_hybrid_metrics.json").read_text())
    assert r["audit"] == baseline["audit"]
    assert r["summary"] == relevance([i["grade"] for i in r["items"]])
    assert len(set((x["question"], x["label"]) for x in r["items"])) == 20


def test_probability_alignment_excludes_rule_confirmations():
    row = combo()
    layout = layout_for(row)
    c = checks(layout, ["TRUE", "UNKNOWN", "UNKNOWN", "UNKNOWN"])
    for x in c:
        x["source"] = "k"
    rec = dict(
        base=3, choice=3, method="combination", checks=c, kind="group", beliefs=[1, 0.1, 0.5, 0.9]
    )
    result = group_metrics([row], [rec], [3])
    assert result["combination_estimates"] == dict(compared=3, matched=2, abstained=1)
    assert result["derived_truth"] == dict(compared=1, matched=1)


@pytest.mark.parametrize("year", [2019, 2020])
def test_published_aggregates_match_frozen_cohort_and_changes(year):
    from tools.run_reasoning import DATA, read, digest

    split = read(DATA / "exam_reasoning_split.json")["papers"][str(year)]
    lock_data = read(DATA / f"exam_reasoning_lock_{year}.json")
    result = read(DATA / f"exam_reasoning_metrics_{year}.json")
    assert result["lock"] == digest(lock_data) and split["batch"] == lock_data["batch"]
    assert lock_data["calibration"] == digest(read(DATA / "exam_reasoning_calibration.json"))
    for name, omit in (("all", []), ("distinct", split["overlaps"])):
        m = result[name]
        assert (
            m["routed"]["questions"]
            == 20 - len(omit)
            == sum(v["questions"] for v in m["kinds"].values())
        )
        assert m["routed"]["correct"] == sum(v["correct"] for v in m["kinds"].values())
        assert m["routed"]["correct"] - m["base"]["correct"] == len(m["changes"]["fixed"]) - len(
            m["changes"]["lost"]
        )
        assert not set(map(int, m["errors"])) & set(omit)
        assert m["routed"]["questions"] - m["routed"]["correct"] == len(m["errors"])
    assert result["target_80"] == (result["all"]["routed"]["correct"] >= 16)
