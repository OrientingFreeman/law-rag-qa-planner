from dataclasses import replace
from types import SimpleNamespace

import pytest

from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_authority_scope import case_scope, case_statements
from law_rag.reasoning.exam_authority_scope import statutory_scope
from law_rag.reasoning.exam_composite import Split
from law_rag.reasoning.exam_decisions import layout_for
from law_rag.reasoning.exam_diagnostics import diagnose, implied_labels
from law_rag.reasoning.exam_equivalence import ScopeIndex
from law_rag.reasoning.exam_independent import verdict
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.exam_opposition import OppositionIndex
from law_rag.reasoning.exam_proof_run import RuleRun
from law_rag.reasoning.exam_relevance import mismatch, screen
from tools.exam_contribution import ARMS, freeze, paper
from tools.exam_contribution import DATA, read
from tools.score_contribution import agreement, metrics, REVIEW_PIN


def test_freeze_all_arms():
    choices = dict.fromkeys(ARMS, 1)
    report = dict(records=[dict(arms=choices)])
    locked = freeze(report)
    assert set(locked["predictions"]) == set(ARMS)
    choices["rules"] = None
    assert locked["result"] != freeze(report)["result"]
    assert locked["predictions"]["direct"] == freeze(report)["predictions"]["direct"]
    with pytest.raises(ValueError):
        freeze(dict(records=[]))


def test_no_reserved_run(tmp_path):
    (tmp_path / "batches").mkdir()
    for y in (2017, 2018):
        (tmp_path / "batches" / str(y)).write_text('{"year":%d}' % y)
        with pytest.raises(ValueError):
            paper(tmp_path, y)


def test_no_inferred_labels_from_counts_or_superlatives():
    for kind, stem in (("count", "개수"), ("single", "가장 적절한 것")):
        assert implied_labels([stem], Split(kind, ("A",), ("x",), (1, 2, 3, 4)), 1) == [None]


def test_error_signals_distinguish_proof_and_selection():
    r = dict(
        arms=dict(direct=2, rag=1, stage115=2, rules=None, integrated=1),
        kind="group",
        shared=True,
        checks=[
            dict(state="FALSE"),
            dict(state="UNKNOWN", differences=["actor", "force"], source=None),
        ],
    )
    assert set(diagnose(r, [True, False], 2)) == {
        "retrieval_regression",
        "selection_regression",
        "rule_disagrees_with_implied_label",
        "missing_assignment",
        "fact_scope_review",
        "legal_effect_review",
        "fact_application_review",
        "combination_review",
    }
    assert not diagnose(r, [False, True], 1)


def unit(text, key="u", title="", status="new", source="act", day="2019-01-01"):
    return Unit(key, key, title, text, source, day, status)


def test_scope_comparison_is_local_and_never_proof():
    assert mismatch("구속의 취소", unit("보석의 청구")) == ["custody"]
    assert not mismatch("구속의 취소", unit("구속을 취소하거나 보석을 허가"))
    assert not mismatch("국선변호인", unit("변호인"))
    assert mismatch("증명력", unit("증거능력")) == ["evidence"]


def test_repack_replaces_mismatch_without_suppressing_same_source_elsewhere():
    row = ["옳은 것은?", "구속취소", "보석", "기타", "기타2"]
    units = {"a": unit("보석", "a"), "b": unit("구속 취소", "b")}
    engine = SimpleNamespace(day="2020-02-01", sources=units)
    ranked = [dict(id=k, score=1.0, accepted=True) for k in units]
    rec = dict(options=[dict(label=l, ranked=ranked, candidate="a") for l in "ABCD"])
    out = screen(row, rec, engine, len)
    assert [o["candidate"] for o in out["options"][:2]] == ["b", "a"]
    assert rec["options"][0]["candidate"] == "a"
    units["a"] = unit("보석", "a", day="2022-01-01")
    with pytest.raises(ValueError):
        screen(row, rec, engine, len)


def test_case_locators_and_no_unreviewed_title_proof():
    u = unit(
        "피고인이 출석한 경우에는 심리한다.",
        title="심리할 수 있는지(적극)",
        status="discovery",
        source="p001",
    )
    scope = case_scope(u, set())
    clause = scope["holdings"][0]
    assert scope["review_only"] and scope["stance"] == "적극"
    for slot in ("condition", "effect"):
        ref = clause[slot]
        assert ref["hash"] == digest(u.text[ref["start"] : ref["end"]])
    assert not case_statements(u, set())


def test_case_scope_rejects_divided_or_changed_sources():
    u = unit("심리한다.", status="precedent_review", source="p001")
    assert not case_scope(u, set())["review_only"]
    assert case_scope(u, {u.ref})["review_only"]
    assert case_scope(
        unit("[반대의견] 심리한다.", source="p001", status="precedent_review"), set()
    )["review_only"]


BANK = SimpleNamespace(year=2019)


def test_two_clause_law_never_loses_proviso_or_time():
    u = unit(
        "법원은 청구가 있는 때에는 7일 이내에 통지해야 한다. 다만, 신청이 없는 경우에는 그러하지 아니하다."
    )
    a, b = statutory_scope(u, BANK)["clauses"]
    assert a["condition"] and a["periods"] == ("7일이내",) and a["force"] == "의무"
    assert not a["exception"] and b["exception"]
    assert statutory_scope(unit("전항을 준용한다."), BANK)["review_only"]
    assert statutory_scope(unit("법원은 통지해야 한다.", status="discovery"), BANK)["review_only"]


def sandbox(*units):
    return SimpleNamespace(
        sources={u.key: u for u in units}, changed=set(), day="2020-01-01", bank=BANK
    )


def test_full_equivalence_preserves_scope():
    law = unit("법원은 신청이 있는 때에는 증인ㆍ감정인의 출석을 요구할 수 있다.")
    index = ScopeIndex(sandbox(law))
    assert index.search("법원이 신청이 있는 때에는 증인․감정인의 출석을 요구할 수 있다.")[0][
        "truth"
    ]
    assert not index.search("법원이 증인․감정인의 출석을 요구할 수 있다.")
    assert not index.search(law.text.replace("법원", "검사"))
    assert not index.search(law.text.replace("신청", "동의"))
    assert not ScopeIndex(sandbox(unit(law.text, status="discovery"))).search(law.text)


def test_contrast_keeps_both_predicates():
    u = unit("신청은 정지하는 효력이 없다. 단 검사는 정지할 수 있다.")
    idx = ScopeIndex(sandbox(u))
    assert idx.search("신청은 정지하는 효력이 없지만 검사는 정지할 수 있다.")
    assert not idx.search("신청은 정지하는 효력이 없다.")
    assert not idx.search("신청은 정지하는 효력이 없지만 법원은 정지할 수 있다.")


@pytest.mark.parametrize(
    "source,claim,value",
    [
        ("항소의 제기기간은 7일로 한다.", "항소 제기기간은 8일이다.", "FALSE"),
        ("항소의 제기기간은 7일로 한다.", "상고 제기기간은 8일이다.", "UNKNOWN"),
        ("항소의 제기기간은 7일로 한다.", "항소 제기기간은 7개월이다.", "UNKNOWN"),
        (
            "고소는 제2심판결의 선고 전까지 취소할 수 있다.",
            "고소는 제3심판결 선고 전까지 취소할 수 있다.",
            "FALSE",
        ),
        (
            "고소는 제2심판결의 선고 전까지 취소할 수 있다.",
            "고소는 제1심판결 선고 전까지 취소할 수 있다.",
            "UNKNOWN",
        ),
        ("법원은 결정을 통지할 수 있다.", "법원이 결정을 통지해야 한다.", "UNKNOWN"),
        ("법원은 결정을 통지할 수 있다.", "법원이 결정을 통지할 수 없다.", "FALSE"),
        (
            "영장의 효력이 소멸한 때에는 조건은 즉시 그 효력을 상실한다.",
            "영장의 효력이 소멸하는 경우에도 조건이 즉시 효력을 상실하는 것은 아니다.",
            "FALSE",
        ),
        (
            "영장의 효력이 소멸한 때에는 조건은 즉시 그 효력을 상실한다.",
            "영장의 효력이 소멸하는 경우에도 조건이 효력을 상실하는 것은 아니다.",
            "UNKNOWN",
        ),
    ],
)
def test_closed_opposition(source, claim, value):
    assert verdict(OppositionIndex(sandbox(unit(source))).search(claim)) == value


def test_opposing_sources_do_not_vote_by_count():
    a = unit("법원은 결정을 통지할 수 있다.", "a")
    b = unit("법원은 결정을 통지할 수 없다.", "b")
    assert verdict(OppositionIndex(sandbox(a, b)).search(a.text)) == "CONFLICT"


def test_undefined_precision_when_nothing_proved():
    m = agreement([(None, True), (True, None)])
    assert m["accuracy"] is None and m["error_rate"] is None
    assert m["coverage"] == 0 and m["labelled"] == m["abstained"] == 1
    m = agreement([(None, False), (True, True), (False, True), (False, None)])
    assert m["error_rate"] == 50 and m["coverage"] == 66.67 and m["correct_over_labelled"] == 33.33


def test_frozen_review_has_no_keys_or_text():
    sample = read(DATA / "exam_contribution_review.json")
    assert digest(sample) == REVIEW_PIN and set(sample) == {"2019", "2020"}
    assert all(set(x) == {"claim", "value", "sources"} for group in sample.values() for x in group)


def test_metrics_report_abstentions_without_rescaling():
    row = ["옳은 것은?", "a", "b", "c", "d"]
    layout = layout_for(row)
    checks = [
        dict(
            label=k,
            state="UNKNOWN",
            source=None,
            differences=[],
            proofs=[],
            claim=digest([row[0], k, t]),
            reassigned=False,
            rejected=[],
        )
        for k, t in zip(layout.labels, layout.claims)
    ]
    r = dict(
        arms=dict.fromkeys(ARMS, 1) | {"rules": None},
        limits=dict(rule_choice=None),
        decision=dict(choice=1),
        kind=layout.kind,
        shared=False,
        checks=checks,
    )
    data = metrics([row], [r], [1], {})
    assert data["scores"]["rules"]["percent"] == 0
    assert data["scores"]["rules"]["accuracy_answered"] is None
    assert data["scores"]["integrated"]["percent"] == 100
    assert data["coverage"] == 0
    with pytest.raises(ValueError):
        metrics([row], [r], [1], {"unknown": True})
    r["checks"].reverse()
    with pytest.raises(ValueError):
        metrics([row], [r], [1], {})


def test_rule_run_never_needs_any_model_or_key():
    src = unit("법원은 결정을 송달할 수 있다.")
    e = sandbox(src)
    e.prove = lambda stem, body: []
    row = ["옳은 것은?", src.text, "법원은 결정을 송달할 수 없다.", "기타", "기타2"]
    record = dict(
        hits=[],
        options=[
            dict(label=k, ranked=[], candidate=None, original=None, blocked={}) for k in "ABCD"
        ],
    )
    result = RuleRun(e).analyse(row, record)
    assert result["choice"] == 1 and result["limits"]["known"] == 2
    assert [c["state"] for c in result["checks"]] == ["TRUE", "FALSE", "UNKNOWN", "UNKNOWN"]
    row[0] = "가장 적절한 것은?"
    assert RuleRun(e).analyse(row, record)["choice"] is None


def test_listing_is_a_directional_grant_only_for_complete_objects():
    text = "검사는 변호인에게 다음 서류등의 열람·등사를 요구할 수 있다. 1. 당사자가 제출한 서류등 2. 다른 당사자가 제출한 서류등"
    u = replace(unit(text), items=True)
    idx = OppositionIndex(sandbox(u))
    pos = "검사는 변호인에게 당사자가 제출한 서류 등의 열람·등사를 요구할 수 있다."
    assert idx.search(pos)[0]["item"] == 1
    assert verdict(idx.search(pos.replace("있다", "없다"))) == "FALSE"
    assert not idx.search(pos.replace("변호인", "피고인"))
    assert not idx.search(pos.replace("당사자가", "제3자가"))
    assert not OppositionIndex(sandbox(replace(u, text=text.replace("2.", "3.")))).search(pos)


def test_assignment_requires_both_issuances_and_never_reverses_proviso():
    a = unit(
        "동일사건이 사물관할을 달리하는 수개의 법원에 계속된 때에는 법원합의부가 심판한다.", "a"
    )
    claim = a.text.replace("법원합의부가", "먼저 공소를 받은 법원이")
    b = unit(claim.replace("달리", "같이") + " 단, 예외가 있다.", "b")
    assert not OppositionIndex(sandbox(a)).search(claim)
    assert not OppositionIndex(sandbox(a, replace(b, source="other"))).search(claim)
    idx = OppositionIndex(sandbox(a, b))
    assert verdict(idx.search(claim)) == "FALSE"
    assert not idx.search(a.text.replace("달리", "같이"))
    assert not idx.search(claim.replace("동일사건", "관련사건"))


def test_refuse_tampering_before_opening_key(monkeypatch):
    import tools.score_contribution as scoring

    monkeypatch.setattr(scoring, "validate", lambda batch: "2020-09-26")
    monkeypatch.setattr(scoring, "read", lambda path: {})
    report = dict(records=[dict(arms=dict.fromkeys(ARMS, None))])
    frozen = freeze(report)
    report["records"][0]["arms"]["rules"] = 4
    with pytest.raises(ValueError, match="invalid frozen run"):
        scoring.score(dict(year=2020), report, frozen, None, None)


def test_case_scope_cannot_bypass_cutoff():
    from law_rag.reasoning.exam_authority_scope import describe

    with pytest.raises(ValueError, match="future authority"):
        describe(sandbox(unit("unused", day="2022-01-01")), "u")


def test_ambiguous_or_conflicting_proofs_do_not_force_a_model_answer():
    from law_rag.reasoning.exam_router import route

    row = ["옳은 것은?", "가", "나", "다", "라"]
    checks = [dict(label=k, state="CONFLICT" if k == "B" else "UNKNOWN") for k in "ABCD"]
    chosen = route(layout_for(row), checks, [0.0, 0.0, 9.0, 0.0], [], {})
    assert chosen["method"] == "conflict" and chosen["choice"] is None


def test_fallback_cannot_replace_one_mismatch_with_an_unrelated_source():
    from law_rag.reasoning.exam_relevance import replacement

    a = unit("긴급체포 후 석방", "a", "긴급체포")
    b = unit("결정으로 구속을 취소한다.", "b", "구속의 취소")
    args = ("구속취소를 청구할 수 있다.", ["custody"], [(0.9, "a")])
    assert replacement(*args, sandbox(a)) == ([], [])
    ranks, extra = replacement(*args, sandbox(a, b))
    assert ranks[0][1] == "b" and extra[0]["method"] == "exact_heading"
    for other in (replace(b, day="2025-05-01"), replace(b, status="discovery")):
        assert replacement(*args, sandbox(a, other)) == ([], [])
    assert replacement(*args, sandbox(a, b, replace(b, key="c"))) == ([], [])


@pytest.mark.parametrize("year", [2019, 2020])
def test_published_reports_are_bound_to_predictions_and_denominators(year):
    frozen = read(DATA / f"exam_contribution_lock_{year}.json")
    old = read(DATA / f"exam_reasoning_lock_{year}.json")
    result = read(DATA / f"exam_contribution_metrics_{year}.json")
    assert result["lock"] == digest(frozen) and result["review"] == REVIEW_PIN
    assert frozen["raw"] == old["raw"] and frozen["audit"] == old["audit"]
    assert frozen["predictions"]["stage115"] == old["predictions"]["choice"]
    assert set(frozen["predictions"]) == set(ARMS)
    for group in ("all", "distinct"):
        m = result[group]
        assert sum(m["states"].values()) == m["claims"]
        assert m["confirmed"] == sum(m["states"].get(k, 0) for k in ("TRUE", "FALSE"))
        for k, s in m["scores"].items():
            assert 0 <= s["correct"] <= s["answered"] <= s["questions"]
            assert s["answered"] + s["abstained"] == s["questions"]
            assert s["target_80"] == (s["correct"] * 5 >= 4 * s["questions"])
        for pair, diff in m["changes"].items():
            a, b = pair.split("_to_")
            assert m["scores"][b]["correct"] - m["scores"][a]["correct"] == len(
                diff["fixed"]
            ) - len(diff["lost"])
        for k in ("sample", "implied", "model_estimates"):
            stat = m[k]
            assert stat["correct"] + stat["incorrect"] == stat["compared"]
            assert stat["compared"] + stat["abstained"] == stat["labelled"]
