"""Artificial hearings and adversarial mutations. No real exam or cache required."""

from copy import deepcopy
from dataclasses import replace
import json
import sys

import pytest

from law_rag.reasoning import exam_case_application as application
from law_rag.reasoning.exam_authorities import AuthorityIndex
from law_rag.reasoning.exam_entailment import YES, NO
from law_rag.reasoning.exam_holding_patterns import Effect
from law_rag.reasoning.exam_precedents import PrecedentIndex
from law_rag.reasoning.exam_precedent_sources import spec, rule
from tools import evaluate_choices as cli

SEARCH = "검사가 기소 이후 수소법원 외의 지방법원 판사에게 청구해 발부받은 영장에 의해 압수·수색을 하였다. 이 경우 그에 따라 수집된 증거는 원칙적으로 유죄의 증거로 쓸 수 없다."
WITNESS = "법정에 출석한 증인 甲이 정당하게 증언거부권을 행사해 증언을 거부하였다. 이 경우 형사소송법 제314조의 ‘그 밖에 이에 준하는 사유로 인하여 진술할 수 없는 때’에 해당한다."
NOTICE = "검사가 피의자 A를 신문하면서 A에게 사전에 진술거부권을 고지하지 않은 경우 진술의 임의성이 인정되더라도 A의 진술은 증거능력이 없다."
LIMIT = "경찰관은 경찰관서로 임의동행한 사람을 여섯 시간을 넘겨 경찰관서에 머물게 할 수 있다."
INQUIRY = "기록상 진술증거의 임의성에 대하여 의심할 만한 사정이 나타나 있는 경우 법원은 직권으로 그 임의성 여부에 관해 조사를 해야 한다."
TAIL = "검사가 그 임의성의 의문점을 없애는 증명을 하지 못한 경우 그 진술증거의 증거능력이 인정되지 않는다."
JOINT = INQUIRY.removesuffix("한다.") + "하고, " + TAIL


def case(key, rows, year=2012):
    for row in rows.values():
        row["rule"] = rule(row)
    return dict(
        id=key,
        day=f"{year}-01-01",
        docket="2010도" + key[1:],
        rows=rows,
        citations=[],
        facts=[],
        linked=[],
    )


@pytest.fixture
def docs(monkeypatch):
    # Construct artificial proof anchors from the reviewed slot declarations.
    docs = {}
    for r in application.RULES:
        for ref in r.sources:
            k, n = ref.split(".")
            slots = {s.name: s.anchor for s in r.slots}
            text = (
                " ".join(slots[name] for name in (r.source_order or slots)) + " " + r.effect.anchor
            )
            if r.majority:
                text = "[다수의견] " + text + " [반대의견] 달리 판단한다"
            rows = docs.setdefault(k, {})
            if len(text) > len(rows.get(n, {}).get("text", "")):
                rows[n] = dict(title="검토", text=text)
    data = {k: case(k, rows) for k, rows in docs.items()}
    pair = case(
        "p93000",
        {
            "1": dict(
                title="심사보조원의 임시 권한이 인정되는지 여부(소극)",
                text="보조원은 임시 권한이 없다.",
            )
        },
    )
    data[pair["id"]] = pair
    monkeypatch.setitem(application.REVIEWED, "p93000.1", pair["docket"])
    specs = {k: spec(d) for k, d in data.items()}
    monkeypatch.setattr(application, "catalog", lambda: specs)
    return data


@pytest.fixture
def engine(docs):
    return application.CaseApplication(PrecedentIndex(docs, 2026))


def frame():
    return dict(
        hold="no_rule",
        precedent={"reason": "retrieval_only"},
        alignment={"reason": "partial"},
        authority={"reason": "retrieval_only"},
        diagnosis={},
    )


@pytest.mark.parametrize(
    "text,expected",
    [
        (WITNESS, NO),
        (WITNESS.replace("해당한다", "해당하지 않는다"), YES),
        (SEARCH, YES),
        (SEARCH.replace("쓸 수 없다", "삼을 수 있다"), NO),
        (NOTICE, YES),
        (NOTICE.replace("없다", "인정된다"), NO),
        (LIMIT, NO),
        (LIMIT.replace("있다", "없다"), YES),
        ("심사보조원의 임시 권한이 인정되지 아니한다.", YES),
        ("심사보조원의 임시 권한이 인정되는 것이다.", NO),
    ],
)
def test_full_matches(engine, text, expected):
    audit, steps = engine.compare(text, detail=True)
    assert steps and {s["verdict"] for s in steps} == {expected}
    for p in audit["proofs"]:
        for field in p["fields"] + ["effect"]:
            assert p["normalized_source"][slice(*p["source_ranges"][field])]
            assert p["normalized_claim"][slice(*p["claim_ranges"][field])]
        assert (p["source_field"] == "title") == ("보조원" in text)


@pytest.mark.parametrize(
    "text",
    [
        WITNESS.replace("정당하게", ""),
        WITNESS.replace("314", "313"),
        WITNESS.replace("증인", "피고인"),
        WITNESS.replace("정당하게", "부당하게"),
        NOTICE.replace("A에게", "B에게"),
        NOTICE.replace("A의 진술", "피고인 A의 진술"),
        NOTICE.replace("미리", "").replace("사전에", ""),
        NOTICE.replace("검사", "변호인"),
        NOTICE.replace("고지하지 않은", "고지한"),
        NOTICE.replace("인정되더라도", "부인되더라도"),
        SEARCH.replace("기소 이후", "기소 전"),
        SEARCH.replace("원칙적으로", "항상"),
        SEARCH.replace("원칙적으로", ""),
        SEARCH.replace("외의", "소속"),
        SEARCH + " 반대 의견도 있다.",
        LIMIT.replace("여섯", "다섯"),
        LIMIT.replace("넘겨", "동안"),
        LIMIT.replace("임의동행", "긴급체포"),
        "항상 " + LIMIT,
        TAIL,
        "가" * 1700,
    ],
)
def test_never_negate_on_missing_or_changed_fact(engine, text):
    report, steps = engine.compare(text)
    assert not steps and report["reason"] != "verified"


def test_prior_and_veto(engine):
    hits = [{"truth": False}]
    assert engine.review(NOTICE, frame(), hits) is hits
    assert not engine.review(NOTICE, frame(), [], passage="별개의 사건")
    assert not engine.review(NOTICE, dict(frame(), comparisons=[1]), [])
    assert not engine.review(NOTICE, dict(frame(), hold="compound_review"), [])
    assert not engine.review(NOTICE, dict(frame(), llm={"reason": "force_conflict"}), [])
    f = dict(frame(), hold="compound_review", precedent={"reason": "protected_hold"})
    assert engine.review(SEARCH, f, [])[0]["truth"]
    assert f["application"]["fact_bridge"]
    f = frame()
    assert len(engine.review(NOTICE, f, [])[0]["references"]) == 2
    assert "진술" not in json.dumps(f["application"], ensure_ascii=False)


def test_chain_requires_both(engine):
    f = frame()
    assert engine.review(JOINT, f, [])[0]["truth"]
    assert f["alignment"]["operator"] == "all"
    assert len(f["application"]["proofs"]) == 2
    assert not engine.review(JOINT.replace("인정되지 않는다", "인정된다"), frame(), [])[0]["truth"]
    assert not engine.review(JOINT.replace("법원", "검찰"), frame(), [])
    assert not engine.review(JOINT.replace("검사가", "피고인이"), frame(), [])
    for p in engine.projections:
        if p.unit.source == "p84842":
            one = deepcopy(engine)
            one.projections = [q for q in one.projections if q.unit.key != p.unit.key]
            assert not one.review(JOINT, frame(), [])


def test_no_new_or_changed_evidence(docs):
    for year in (None, 2011, 2012):
        assert not application.CaseApplication(PrecedentIndex(docs, year)).compare(SEARCH)[1]
    index = PrecedentIndex(docs, 2026)
    index.changed[docs["p149734"]["docket"]].add("p0000")
    assert application.CaseApplication(index).compare(SEARCH)[0]["reason"] == "change_review"
    docs["p149734"]["rows"]["1"]["text"] += "변경"
    with pytest.raises(ValueError):
        application.CaseApplication(index)


def test_conflict_overrides_ranking(engine):
    p = next(x for x in engine.projections if x.rule.name == "post_indictment_search")
    e = p.rule.effect
    opposite = replace(p.rule, effect=Effect(e.anchor, e.contradicts, e.agrees))
    engine.projections.append(application.compile_rule(engine.index, opposite, p.unit))
    report, steps = engine.compare(SEARCH)
    assert report["reason"] == "conflict" and not steps


def test_sentence_boundaries(monkeypatch):
    markers = (("actor", "보조원은"), ("limit", "특별한사정"))
    effect = Effect("금지된다", "금지된다", "허용된다")
    monkeypatch.setattr(application, "SENTENCES", (("test", "p93000.1", markers, effect),))
    source = "보조원은 조회를 하더라도 특별한 사정이 없다면 재전송이 금지된다."
    data = case("p93000", {"1": dict(title="심사", text="설명한다. " + source)})
    index = PrecedentIndex({"p93000": data}, 2026)
    derived = list(application.sentence_rules(index))[0]
    assert derived.slots[1].anchor == "특별한사정이없다면재전송이"
    index.bank.units["p93000.1"] = replace(index.bank.units["p93000.1"], text=source + " " + source)
    with pytest.raises(ValueError):
        list(application.sentence_rules(index))


def test_probe_attribution(engine):
    rows = [
        ["옳은 것은?", SEARCH, NOTICE, "조사는 오후에 진행한다.", "사건 관계인이 이의를 제기한다."]
    ]
    args = dict(bank=AuthorityIndex({}, 2026), authority_trace=True)
    with pytest.raises(ValueError):
        cli.probe(rows, 2026, apply_cases=True, **args)
    old = cli.probe(rows, 2026, precedents=engine.index, **args)
    new = cli.probe(rows, 2026, precedents=engine.index, apply_cases=True, **args)
    assert new["application"]["resolved"] == new["proposed"] - old["proposed"] == 2
    assert new["precedents"] == old["precedents"] and not new["answered"]
    assert "normalized_source" not in str(new) and "피의자" not in str(new)


def test_cli_requires_verified_sources(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["cli", "analyze", SEARCH, "--apply-cases"])
    with pytest.raises(SystemExit):
        cli.main()


@pytest.mark.parametrize(
    "claim,field,status",
    [
        (SEARCH.replace("검사가", "변호인이"), "actor", "changed"),
        (SEARCH.replace("원칙적으로", ""), "qualification", "missing"),
        (WITNESS.replace("정당하게", ""), "lawfulness", "missing"),
        (LIMIT.replace("여섯", "일곱"), "duration", "changed"),
    ],
)
def test_explain_single_gap_without_decision(engine, claim, field, status):
    report, steps = engine.compare(claim, detail=True)
    assert not steps and report["proofs"] == []
    gap = report["differences"][0]
    assert (gap["field"], gap["status"]) == (field, status)
    assert "differences" not in engine.compare(claim)[0]
