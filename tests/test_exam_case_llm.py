"""Unseen synthetic headings, counterfactuals, and deliberately faulty selectors."""

import json
import sys

import pytest

from law_rag.reasoning import exam_case_llm as cases
from law_rag.reasoning.exam_authorities import AuthorityIndex
from law_rag.reasoning.exam_precedent_sources import spec, rule
from law_rag.reasoning.exam_precedents import PrecedentIndex
from tools import evaluate_choices as cli

TITLE = "검사가 심사서를 제출하지 아니한 경우, 임시심사 절차가 적용되는지 여부(적극)"
CLAIM = "검사가 심사서를 제출하지 않은 경우, 임시심사 절차가 적용된다."
HOLDING = "검사가 심사서를 반환한 경우에는 특별한 사정이 없는 한 임시심사를 요청할 수 없다."


def document(key, title=TITLE, text=HOLDING):
    row = dict(title=title, text=text)
    row["rule"] = rule(row)
    return dict(
        id=key,
        docket="2008도" + key[1:],
        day="2008-02-01",
        rows={"1": row},
        citations=[],
        facts=[],
        linked=[],
    )


class Selector:
    def __init__(self):
        self.calls = []

    def select(self, body, passage, tasks):
        self.calls.append(tasks)
        return {k: 1 for k in tasks}


def make(monkeypatch, *others, year=2026):
    docs = {d["id"]: d for d in [document("p99001"), *others]}
    specs = {k: spec(d) for k, d in docs.items()}
    monkeypatch.setattr(cases, "catalog", lambda: specs)
    for field in (cases.TITLES, cases.HOLDINGS):
        monkeypatch.setitem(field, "p99001.1", docs["p99001"]["docket"])
    return cases.CaseGeneralizer(PrecedentIndex(docs, year), Selector())


@pytest.fixture
def engine(monkeypatch):
    return make(monkeypatch)


def frame():
    return dict(
        hold="no_rule",
        precedent=dict(reason="retrieval_only", candidates=[{"id": "p99001.1"}]),
        application=dict(reason="no_scope"),
        alignment=dict(reason="partial"),
        authority=dict(reason="retrieval_only"),
        diagnosis=dict(rules=[]),
    )


@pytest.mark.parametrize(
    "ending,truth", [("된다", True), ("되지 않는다", False), ("되지 아니한다", False)]
)
def test_model_grounds_scope_and_effect(engine, ending, truth):
    text = CLAIM.replace("된다", ending)
    f = frame()
    hits = engine.review(text, f, [], detail=True)
    assert hits[0]["truth"] is truth
    audit = f["case_llm"]
    assert audit["source"] == TITLE and audit["reason"] == "verified"
    assert text[slice(*audit["selected_scope"])] == "검사가 심사서를 제출하지 않은 경우"
    assert TITLE[slice(*audit["source_ranges"]["roles"][0])] == "검사가"
    assert f["alignment"]["steps"][0]["sources"][0]["id"] == "p99001.1"
    assert set(engine.model.calls[0]) == {"case_link", "case_scope"}


@pytest.mark.parametrize(
    "before,after",
    [
        ("검사가", "피고인이"),
        ("제출하지 않은", "제출한"),
        ("심사서를", "심사서 2부를"),
        ("제출하지 않은 경우, ", "제출하지 않은 경우에도 "),
        ("검사가 심사서를 제출하지 않은 경우, ", ""),
        ("절차가", "절차만"),
        ("적용된다", "적용될 수 있다"),
        ("적용된다", "적용되지 않아야 한다"),
        ("적용된다.", "적용된다. 다만 예외가 있다."),
    ],
)
def test_no_inference_by_similarity(engine, before, after):
    f = frame()
    assert not engine.review(CLAIM.replace(before, after), f, [])
    assert f["case_llm"]["reason"] != "verified"


def test_negation_and_condition_in_holding(engine):
    for tail, truth in (("요청할 수는 없다.", True), ("요청할 수 있다.", False)):
        text = HOLDING.replace("요청할 수 없다.", tail)
        f = frame()
        assert engine.review(text, f, [])[0]["truth"] is truth
        assert f["case_llm"]["field"] == "holding"
        assert f["case_llm"]["source_ranges"]["qualifiers"]
        assert not engine.review(text.replace("특별한 사정이 없는 한 ", ""), frame(), [])


def test_negative_suffix_before_short_positive():
    assert cases.predicate("이 사건에 해당하지 아니한다.") == cases.predicate(
        "이 사건에 해당하지 않는다."
    )
    assert cases.predicate("이 사건에 해당한다.")[1] == 0
    assert cases.predicate("이 사건에 해당하지 아니한다.")[1] == 1


@pytest.mark.parametrize(
    "value,reason",
    [
        (None, "invalid_selection"),
        ({}, "invalid_selection"),
        ({"case_link": 1, "case_scope": 1, "truth": True}, "invalid_selection"),
        ({"case_link": 1, "case_scope": True}, "invalid_selection"),
        ({"case_link": 1, "case_scope": "1"}, "invalid_selection"),
        ({"case_link": -1, "case_scope": 1}, "invalid_selection"),
        ({"case_link": 7, "case_scope": 1}, "invalid_selection"),
        ({"case_link": 1, "case_scope": 2}, "condition_review"),
        ({"case_link": 1, "case_scope": 0}, "abstain"),
        ({"case_link": 0, "case_scope": 1}, "abstain"),
    ],
)
def test_output_contract(engine, value, reason):
    engine.model.select = lambda *_: value
    f = frame()
    assert not engine.review(CLAIM, f, [])
    assert f["case_llm"]["reason"] == reason


def test_error_redacted(engine):
    def fail(*_):
        raise cases.SelectionError("sensitive")

    engine.model.select = fail
    f = frame()
    assert not engine.review(CLAIM, f, [])
    assert f["case_llm"]["reason"] == "model_error" and "sensitive" not in str(f)


def test_protected_holds_and_veto(engine):
    hit = [dict(truth=False)]
    assert engine.review(CLAIM, frame(), hit) is hit
    for field, reason in (
        ("application", "partial"),
        ("authority", "ambiguous"),
        ("precedent", "date_review"),
        ("alignment", "conflict"),
    ):
        f = frame()
        f[field]["reason"] = reason
        assert not engine.review(CLAIM, f, []) and "case_llm" not in f
    assert not engine.review(CLAIM, frame(), [], passage="별도의 사건")
    assert not engine.model.calls
    f = frame()
    f["llm"] = {"reason": "force_conflict"}
    assert not engine.review(CLAIM, f, [])
    assert f["case_llm"]["reason"] == "alignment_conflict"


def test_integrity_and_change(engine):
    index = engine.index
    index.changed["2008도99001"].add("p99002")
    f = frame()
    assert not engine.review(CLAIM, f, []) and f["case_llm"]["reason"] == "change_review"
    index.docs["p99001"]["rows"]["1"]["text"] += "변경"
    with pytest.raises(ValueError, match="changed precedent"):
        engine.review(CLAIM, frame(), [])


def test_global_conflict_outside_shortlist(monkeypatch):
    opposite = TITLE.replace("아니한", "않은").replace("적극", "소극")
    engine = make(monkeypatch, document("p99002", opposite))
    f = frame()
    assert not engine.review(CLAIM, f, [])
    assert f["case_llm"]["reason"] == "conflict"


def test_unreviewed_and_unsupported_year(monkeypatch):
    engine = make(monkeypatch, document("p99002"))
    f = frame()
    f["precedent"]["candidates"] = [{"id": "p99002.1"}]
    assert not engine.review(CLAIM, f, []) and f["case_llm"]["reason"] == "unreviewed"
    engine = make(monkeypatch, year=2012)
    f = frame()
    assert not engine.review(CLAIM, f, []) and f["case_llm"]["reason"] == "date_review"


def test_probe_stage_isolation(engine):
    rows = [
        ["옳은 것은?", CLAIM, "심판의 순서를 정한다.", "모든 준비를 마쳤다.", "일요일에 도착한다."]
    ]
    args = dict(bank=AuthorityIndex({}, 2026), authority_trace=True, precedents=engine.index)
    old = cli.probe(rows, 2026, apply_cases=True, **args)
    new = cli.probe(rows, 2026, case_llm=engine.model, **args)
    assert "case_llm" not in old
    assert new["case_llm"]["resolved"] == new["proposed"] - old["proposed"] == 1
    for field in ("application", "precedents", "discovery"):
        assert new[field] == old[field]
    assert "심사서" not in json.dumps(new, ensure_ascii=False)


def test_cli_requires_cache(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["cli", "analyze", CLAIM, "--case-llm-dir", "no-model"])
    with pytest.raises(SystemExit):
        cli.main()


def test_never_project_one_sentence_of_a_larger_rule(monkeypatch):
    doc = document("p99001", text=HOLDING + " 다만 회의 중에는 별도의 예외가 적용된다.")
    engine = make(monkeypatch, doc)
    f = frame()
    assert not engine.review(HOLDING, f, [])
    assert f["case_llm"]["reason"] == "unreviewed"


def test_same_year_approval_is_held(monkeypatch):
    doc = document("p99001")
    doc["day"] = "2026-01-01"
    engine = make(monkeypatch, doc)
    f = frame()
    assert not engine.review(CLAIM, f, [])
    assert f["case_llm"]["reason"] == "date_review"


def test_nli_veto_excluded_from_resolved(engine, monkeypatch):
    def veto(text, year, frame, hits, model):
        return dict(checked=True, basis="test", veto=bool(hits)), []

    monkeypatch.setattr(cli.entailment, "review", veto)
    result = cli.probe(
        [["옳은 것은?", CLAIM, "준비를 마쳤다.", "기한의 정함이 없다.", "심사를 한다."]],
        2026,
        bank=AuthorityIndex({}, 2026),
        precedents=engine.index,
        case_llm=engine.model,
        nli=object(),
    )
    assert result["case_llm"]["vetoed"] == 1
    assert (
        result["case_llm"]["resolved"]
        == result["application"]["resolved"]
        == result["proposed"]
        == 0
    )


def test_replay_validates_baseline_and_new_proof(engine):
    from tools.check_exam_case_llm import digest, measure

    rows = [["옳은 것은?", CLAIM, "준비를 마쳤다.", "기한의 정함이 없다.", "심사를 한다."]]
    bank = AuthorityIndex({}, 2026)
    prior = cli.probe(
        rows,
        2026,
        bank=bank,
        precedents=engine.index,
        apply_cases=True,
        raw_paper=True,
        authority_trace=True,
    )
    old = dict(trace=digest(prior["authority_trace"]), prediction_digest=prior["prediction_digest"])
    report = measure(rows, bank, engine.index, None, old, model=engine.model)
    assert report["fresh"] == [("probe-1:1", True, ["p99001.1"])]
    with pytest.raises(ValueError, match="stage 32 drift"):
        measure(rows, bank, engine.index, None, dict(old, trace="wrong"), model=engine.model)
