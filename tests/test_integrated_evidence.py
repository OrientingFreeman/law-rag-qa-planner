import json
from pathlib import Path

import pytest

from law_rag.reasoning.integrated_choices import SCHEMA, audit, compare_pilots, suggest, PILOTS
from law_rag.reasoning.integrated_evidence import assess
from law_rag.reasoning.legal_schema import LegalReasoningSchema, ReviewStatus
from tools.review_integrated_evidence import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/legal_reasoning/integrated_evidence.json"
CASE = json.loads(EXAMPLE.read_text(encoding="utf-8"))
WHEN = CASE["as_of"]
STATEMENT = CASE["statement"]
REPORT = CASE["reported"]
USE = CASE["use"]
CONCEPT = dict(
    schema="legal_choices.concept.v1",
    version="lc-topic-1",
    subject="형사소송법",
    primary=True,
    ready=True,
    concept_id="pmix",
    release="r",
    question_id="q",
    paper_id="p",
)
Q = dict(
    schema="legal_choices.retrieval.v1",
    release="r",
    question_id="q",
    paper=dict(subject="형사소송법", year=2026, id="p"),
    as_of=None,
    stem="PRIVATE",
    units=[dict(id="q:option:1", kind="option", body="SECRET 피의자신문조서에 증거동의한 경우")],
    answer="ANSWER",
    learner="PERSONAL",
)


def review(**updates):
    r = assess(**{**CASE, **updates})
    graph = r.graph()
    assert all(n.review_status == ReviewStatus.REVIEW_REQUIRED for n in graph.nodes)
    assert LegalReasoningSchema.from_dict(json.loads(graph.to_json())).to_json() == graph.to_json()
    assert r.to_dict()["review_required"] and r.to_dict()["admissibility"] is None
    return r


def test_composite_trace_and_shared_authorities():
    r = review()
    d = r.to_dict()
    assert d["order"] == ["exclusion", "confession", "hearsay", "agreement", "corroboration"]
    assert set(d["order"]) == set(d["stages"])
    assert d["holds"] == [] and not d["follow_up"]
    assert d["links"] == ["confession.voluntary -> agreement.voluntary"]
    assert d["reference_modules"]["318"] == ["hearsay", "agreement"]
    assert d["reference_modules"]["308-2"] == ["exclusion", "agreement"]
    assert d["stages"]["confession"]["corroboration_route"] == "combined_weight_review"
    ids = [n.node_id for n in r.graph().nodes]
    assert ids.count("authority.318") == 1
    assert "agreement.fact.voluntary" in ids and "confession.fact.voluntary" in ids


@pytest.mark.parametrize("when", [None, "2026-10-01", "2026-12-24", "2026-12-25"])
def test_mixed_date_cannot_leak_individual_results(when):
    r = review(as_of=when)
    d = r.to_dict()
    assert d["route"] == "date_review" and d["edition"] is None
    assert not d["stages"] and not d["reference_modules"] and not r.graph().nodes


def test_newer_standalone_window():
    assert (
        assess(as_of="2026-12-24", use=dict(USE, voluntary=True)).to_dict()["route"]
        == "review_required"
    )


@pytest.mark.parametrize(
    "updates",
    [
        dict(as_of="2026-02-29"),
        dict(collection=[]),
        dict(statement={"as_of": WHEN}),
        dict(use={"voluntary": 1}),
        dict(use=dict(USE, voluntary=False)),
        dict(search={}),
        dict(statement=dict(STATEMENT, collection=CASE["collection"])),
        dict(reported=dict(REPORT, form="oral")),
        dict(use=dict(USE, material="oral")),
        dict(use=dict(USE, material="object")),
        dict(reported={"consent": 0}),
        dict(statement={"support": [{"kind": "unknown"}]}),
    ],
)
def test_conflicting_or_invalid_inputs(updates):
    with pytest.raises((ValueError, TypeError)):
        assess(**{**CASE, **updates})


def test_empty_case():
    with pytest.raises(ValueError):
        assess(as_of=WHEN)


def test_confession_links_nested_interrogation_once():
    r = review(
        collection=None,
        statement=dict(STATEMENT, collection=CASE["collection"], voluntary=None),
        use=dict(USE, voluntary=True),
    )
    assert "agreement.voluntary -> confession.voluntary" in r.links
    assert r.screens["confession"].collection_route is None
    assert r.screens["exclusion"].route == "no_violation_reported" and not r.holds


def test_no_promotion_from_consent_or_later_warrant():
    event = dict(
        CASE["collection"],
        violation=True,
        caused_collection=True,
        substantial_infringement=True,
        evidence_consent=True,
        derivative=dict(later=True),
    )
    r = review(collection=event)
    assert "exclusion.exclusion_review" in r.holds and "derivative.needs_source_facts" in r.holds
    assert r.to_dict()["stages"]["agreement"]["conditional"]
    assert r.screens["confession"].corroboration_route == "deferred"
    assert not r.screens["confession"].sources


def test_search_includes_its_own_exclusion():
    search = json.loads((EXAMPLE.parent / "search_digital.json").read_text(encoding="utf-8"))
    search.pop("as_of")
    r = review(search=search, collection=None)
    assert "search.procedure_risk" in r.holds and "exclusion.exclusion_review" in r.holds
    assert "derivative.needs_link_facts" in r.holds and "exclusion" not in r.screens
    assert "2011모1839" in r.to_dict()["reference_modules"]
    assert "310" not in r.screens["confession"].references


def test_unresolved_consent_creates_questions_not_an_approval():
    r = review(use=None)
    assert "hearsay.consent -> agreement" in r.links
    assert "hearsay.consent_unresolved" in r.holds
    assert r.to_dict()["follow_up"] and r.screens["confession"].corroboration_route == "deferred"


def test_record_denial_and_consent_conflict():
    reported = dict(REPORT, consent=False, lawful=True, contents_accepted=False)
    r = review(reported=reported)
    assert "hearsay.not_met" in r.holds and "agreement.consent_conflict" in r.holds
    assert review(reported=dict(reported, contents_accepted=True), use=None).holds == ()


def test_impeachment_cannot_be_used_for_corroboration():
    limited = json.loads((EXAMPLE.parent / "impeachment.json").read_text(encoding="utf-8"))
    limited.pop("as_of")
    r = review(use=limited, reported=None)
    assert r.screens["agreement"].route == "impeachment_candidate"
    assert "agreement.limited_use" in r.holds
    assert r.screens["confession"].corroboration_route == "deferred"


def test_corroboration_always_requires_reviewer_facts():
    assert (
        "confession.other_requirements_review"
        in review(statement=dict(STATEMENT, other_requirements_met=None)).holds
    )
    assert "confession.no_independent_support" in review(statement=dict(STATEMENT, support=[])).holds
    assert "confession.exclusion_review" in review(statement=dict(STATEMENT, voluntary=False)).holds


def test_multi_issue_keeps_order_without_exam_or_personal_data():
    c2 = dict(CONCEPT, ready=False, question_id="q2")
    d = audit([Q], [CONCEPT, c2, dict(CONCEPT, primary=False)])
    assert (d["questions"], d["ready"], d["analyzed"], d["multi_units"]) == (2, 1, 1, 1)
    assert d["held"][0]["reason"] == "source_review"
    row = d["rows"][0]
    assert row["schema"] == SCHEMA and row["order"] == ["hearsay", "agreement"]
    assert row["admissibility"] is None and row["date_review"]
    assert not any(v in str(d) for v in ["SECRET", "PRIVATE", "PERSONAL", "ANSWER"])
    assert suggest("피의자신문조서에 증거동의", "", "pmix", "2026-12-24")["modules"]["hearsay"][
        "date_review"
    ]


@pytest.mark.parametrize(
    "text",
    ["공범의 항소", "철회와 취소", "예외", "특별한 사정", "국민참여재판에서 공소사실을 자백한 경우"],
)
def test_weak_out_of_topic_hints_do_not_trigger(text):
    assert not suggest(text, "", "pmix", None)["order"]


def test_explicit_combination_and_article_boundary():
    text = (
        "압수수색영장을 제시하지 않아 위법수집증거가 된 피의자신문조서의 자백과 보강증거 및 증거동의"
    )
    assert suggest(text, "", "pmix", None)["order"] == [
        "search",
        "exclusion",
        "confession",
        "hearsay",
        "agreement",
    ]
    assert suggest("제310조의2 전문법칙", "", "pmix", None)["order"] == ["hearsay"]


@pytest.mark.parametrize(
    "qs,cs",
    [
        ([], [CONCEPT]),
        ([Q, Q], [CONCEPT]),
        ([Q], [CONCEPT, CONCEPT]),
        ([Q], [dict(CONCEPT, ready=False)]),
        ([dict(Q, release="x")], [CONCEPT]),
        ([Q], [dict(CONCEPT, paper_id="x")]),
        ([Q], [dict(CONCEPT, version="next")]),
        ([Q], [dict(CONCEPT, ready=1)]),
        ([dict(Q, as_of="2026-02-29")], [CONCEPT]),
        ([dict(Q, units=Q["units"] * 2)], [CONCEPT]),
        ([Q], [CONCEPT, dict(CONCEPT, release="other", ready=False)]),
    ],
)
def test_refuse_broken_joins(qs, cs):
    with pytest.raises(ValueError):
        audit(qs, cs)


def test_ambiguous_units_are_held_without_partial_rows():
    q = dict(Q, units=[dict(id="q:1", kind="option", body="OX")], passage="ㄱ. 진술조서\nㄴ. ")
    d = audit([q], [CONCEPT])
    assert not d["rows"] and d["held"][0]["reason"] == "segmentation_review"
    q["passage"] = "ㄱ. 진술조서\nㄴ. 증거동의"
    d = audit([q], [CONCEPT])
    assert d["derived"] == 2 and all(r["origin"] == "passage" for r in d["rows"])


def test_cli(tmp_path, monkeypatch, capsys):
    for name, data in [("q", Q), ("c", CONCEPT)]:
        (tmp_path / name).write_text(json.dumps(data), encoding="utf-8")
    args = ["review", "audit", str(tmp_path / "q"), str(tmp_path / "c")]
    monkeypatch.setattr("sys.argv", args + ["--jsonl"])
    main()
    assert json.loads(capsys.readouterr().out)["unit_id"] == "q:option:1"
    monkeypatch.setattr("sys.argv", args + ["--summary"])
    main()
    assert "rows" not in json.loads(capsys.readouterr().out)
    monkeypatch.setattr("sys.argv", ["review", "assess", str(EXAMPLE), "--graph"])
    main()
    assert json.loads(capsys.readouterr().out)["metadata"]["review_required"]


def test_pilot_mismatch_is_not_silently_skipped():
    pilots = {
        k: json.loads(
            (ROOT / f"evaluation/datasets/{v}_review_pilot.json").read_text(encoding="utf-8")
        )
        for k, v in PILOTS.items()
    }
    with pytest.raises(ValueError, match="pilot"):
        compare_pilots(audit([Q], [CONCEPT]), pilots)


def test_reporting_party_and_own_confession_must_agree():
    with pytest.raises(ValueError, match="speaker"):
        review(reported=dict(REPORT, original="other"))


def test_explicit_topic_and_unsupported_form():
    assert suggest("제310조의2 전문법칙", "", "hearsay", None)["order"] == ["hearsay"]
    assert not suggest("압수수색영장의 서명과 날인", "", "search", None)["order"]


def test_combination_counts_are_disjoint():
    q = dict(Q, units=Q["units"] + [dict(id="q:option:2", kind="option", body="다른 문제")])
    d = audit([q], [CONCEPT])
    assert d["combinations"] == {"hearsay+agreement": 1}
    assert d["cross_topic_only"] == 1 and not d["uncovered_by_topic"]
    assert d["units"] == 2 and d["units_with_candidates"] == 1
    assert d["uncovered_units_by_topic"] == {CONCEPT["concept_id"]: 1}
