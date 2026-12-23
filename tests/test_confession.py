import json
from pathlib import Path

import pytest

from law_rag.reasoning.confession import Statement, assess
from law_rag.reasoning.confession_choices import audit, compare_pilot, suggest
from law_rag.reasoning.evidence_review import CHECKED
from law_rag.reasoning.legal_schema import LegalReasoningSchema, ReviewStatus
from tools.review_confession import main

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/legal_reasoning/confession.json"
VALID = dict(
    kind="circumstantial", usable=True, independent=True, same_charge=True, supports_truth=True
)
INTERVIEW = dict(collector="investigator", method="questioning")


def review(**changes):
    args = dict(
        kind="own",
        as_of=CHECKED,
        pressure="none",
        procedure="trial",
        voluntary=True,
        other_requirements_met=True,
    )
    result = assess(Statement(**{**args, **changes}))
    graph = result.graph()
    assert graph.metadata["review_required"] and graph.metadata["admissibility"] is None
    assert all(n.review_status == ReviewStatus.REVIEW_REQUIRED for n in graph.nodes)
    assert LegalReasoningSchema.from_dict(json.loads(graph.to_json())).to_json() == graph.to_json()
    return result


@pytest.mark.parametrize("when", [None, "2026-10-01", "2026-12-24"])
def test_no_unverified_edition(when):
    result = review(as_of=when, collection=INTERVIEW, support=[VALID])
    assert result.route == "date_review" and result.collection_route is None
    assert not result.references and not result.sources and result.to_dict()["edition"] is None


@pytest.mark.parametrize(
    "invalid",
    [
        dict(as_of="2026-02-29"),
        dict(pressure="yes"),
        dict(kind="someone"),
        dict(procedure="special"),
        dict(voluntary=1),
        dict(clear_no_link=True),
        dict(pressure_continues=True),
        dict(promised_benefit=False),
        dict(support={}),
        dict(support=[None]),
        dict(kind="other", support=[VALID]),
        dict(support=[dict(VALID, kind="retelling")]),
        dict(support=[dict(VALID, usable="false")]),
        dict(collection=dict(INTERVIEW, as_of="2026-11-01")),
        dict(collection=dict(INTERVIEW, derivative={})),
        dict(collection=dict(INTERVIEW, method="search")),
    ],
)
def test_malformed_or_inconsistent_input(invalid):
    with pytest.raises(ValueError):
        review(**invalid)


@pytest.mark.parametrize(
    "args,expected",
    [
        (dict(voluntary=False), "exclusion_review"),
        (dict(pressure="prior", pressure_continues=True), "exclusion_review"),
        (dict(pressure="prior", pressure_continues=False), "needs_facts"),
        (dict(pressure="coercion", clear_no_link=True, prosecutor_resolved=False), "exclusion_review"),
        (
            dict(pressure="deception", clear_no_link=False, prosecutor_resolved=True),
            "causation_review",
        ),
        (
            dict(
                pressure="promise",
                promised_benefit=False,
                clear_no_link=True,
                prosecutor_resolved=True,
            ),
            "corroboration_review",
        ),
        (dict(pressure="promise", clear_no_link=True, prosecutor_resolved=True), "needs_facts"),
        (dict(pressure="unknown"), "needs_facts"),
        (dict(voluntary=None), "needs_facts"),
        (dict(other_requirements_met=False), "other_requirements_review"),
        (dict(procedure="unknown"), "procedure_review"),
    ],
)
def test_independent_evidence_cannot_rescue_unresolved_confession(args, expected):
    output = review(**args, support=[VALID])
    assert output.route == expected
    if expected != "corroboration_review":
        assert not output.sources and output.corroboration_route == "deferred"


def test_collection_and_consent_cannot_override_each_other():
    args = dict(
        INTERVIEW,
        violation=True,
        caused_collection=True,
        substantial_infringement=True,
        evidence_consent=True,
    )
    output = review(collection=args, support=[VALID])
    assert output.collection_route == "exclusion_review" and output.route == "collection_review"
    assert not output.sources
    assert {"2010도2094", "308-2", "309"}.issubset(output.references)
    assert review(collection=INTERVIEW).route == "collection_review"
    assert (
        review(collection=dict(INTERVIEW, violation=False), voluntary=False).route
        == "exclusion_review"
    )


def test_accomplice_distinct_from_accused():
    other = review(kind="accomplice")
    assert other.corroboration_route == "not_own_confession"
    assert {"317", "90도1939"}.issubset(other.references) and "309" not in other.references
    assert review(kind="other", voluntary=False).route == "exclusion_review"
    assert review(kind="unknown").to_dict()["follow_up"]
    own = review(support=[dict(VALID, kind="accomplice")])
    assert own.corroboration_route == "combined_weight_review" and "90도1939" in own.references


@pytest.mark.parametrize("procedure", ["trial", "simplified_trial", "summary_order"])
def test_absent_and_empty_inventories(procedure):
    assert review(procedure=procedure).corroboration_route == "inventory_missing"
    assert review(procedure=procedure, support=[]).corroboration_route == "no_independent_support"


def test_immediate_exception_limited_to_corroboration():
    assert review(procedure="immediate").corroboration_route == "immediate_exception"
    assert review(procedure="immediate", voluntary=False).route == "exclusion_review"


def test_separate_charges_and_independence():
    items = [
        dict(kind="retelling"),
        dict(kind="repeated_confession"),
        dict(kind="business_record", same_charge=False),
        dict(VALID, usable=False),
        dict(VALID, independent=False),
        dict(VALID, supports_truth=False),
    ]
    result = review(support=items)
    assert result.corroboration_route == "no_independent_support"
    assert [s["status"] for s in result.sources] == ["same_confession"] * 2 + ["not_supporting"] * 4
    assert not result.to_dict()["follow_up"]
    partial = review(support=[VALID, dict(VALID, kind="observation", independent=None)])
    assert partial.corroboration_route == "needs_facts" and len(partial.to_dict()["follow_up"]) == 1


def test_example_cli(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["review", "assess", str(EXAMPLE), "--graph"])
    main()
    meta = json.loads(capsys.readouterr().out)["metadata"]
    assert meta["corroboration_route"] == "needs_facts" and len(meta["follow_up"]) == 1
    assert "자료 3" in meta["follow_up"][0]


def test_choices_no_grading_or_body():
    meta = dict(release="r", question_id="q")
    q = dict(
        **meta,
        schema="legal_choices.retrieval.v1",
        paper=dict(subject="형사소송법", year=2025),
        as_of=None,
        stem="자백보강법칙",
        units=[dict(id="q:1", body="비공개문구 공동피고인의 진술")],
        original_key="SECRET",
    )
    c = dict(
        **meta,
        schema="legal_choices.concept.v1",
        concept_id="confession",
        primary=True,
        ready=True,
        subject="형사소송법",
    )
    report = audit([q], [c])
    assert report["date_review"] == 1 and report["counts"] == {"accomplice": 1}
    assert "SECRET" not in str(report) and "비공개문구" not in str(report)
    assert not suggest("미분류", "공동피고인")["issues"]
    assert suggest("압수경위")["cautions"]
    pilot = dict(release="r", primary_issue={"q:1": "accomplice"})
    assert compare_pilot(report, pilot)["primary_issue_found"] == 1
    with pytest.raises(ValueError):
        compare_pilot(report, dict(pilot, release="r2"))
    with pytest.raises(ValueError):
        audit([q], [dict(c, primary=False)])
