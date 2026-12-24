import json
from pathlib import Path

import pytest

from law_rag.reasoning.evidence_review import CHECKED
from law_rag.reasoning.exclusion import Collection, assess
from law_rag.reasoning.exclusion_choices import audit, compare_pilot, suggest
from law_rag.reasoning.legal_schema import LegalReasoningSchema, ReviewStatus
from tools.review_exclusion import main

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/legal_reasoning/exclusion.json"


def screen(**updates):
    values = dict(as_of=CHECKED, collector="investigator", method="search")
    result = assess(Collection(**{**values, **updates}))
    graph = result.graph()
    assert graph.knowledge_id == "kr.criminal.exclusion"
    assert graph.metadata["admissibility"] is None and graph.metadata["review_required"]
    assert all(n.review_status == ReviewStatus.REVIEW_REQUIRED for n in graph.nodes)
    assert LegalReasoningSchema.from_dict(json.loads(graph.to_json())).to_json() == graph.to_json()
    return result


def test_search_cutoff_does_not_extend_other_reviews():
    assert screen(as_of="2026-12-24").route == "needs_facts"
    assert screen(as_of="2026-12-24", method="recording").route == "date_review"
    assert screen(as_of="2026-12-24", collector="private").route == "date_review"


@pytest.mark.parametrize("when", [None, "2026-10-01", "2026-12-25"])
def test_date_stops_both_stages(when):
    output = screen(as_of=when, derivative={}, evidence_consent=True)
    assert output.route == "date_review" and output.derivative_route is None
    assert not output.checks and not output.references and output.to_dict()["edition"] is None


@pytest.mark.parametrize(
    "invalid",
    [
        {"as_of": "2026-02-30"},
        {"collector": "police"},
        {"method": "phone"},
        {"violation": 1},
        {"derivative": []},
        {"derivative": {"later": "yes"}},
        {"derivative": {"later": False, "relied_on_primary": True}},
        {"derivative": {"voluntary": True}},
        {"derivative": {"attenuated_or_broken": True}},
        {"statutory_authority": True},
        {"privacy_reviewed": False},
        {"collector": "private", "exception_proved": True},
    ],
)
def test_strict_inputs(invalid):
    with pytest.raises(ValueError):
        Collection(**invalid)


def test_primary_does_not_presume_violation_or_cure():
    assert screen(as_of="2026-10-02").route == "needs_facts"
    assert screen(violation=False).route == "no_violation_reported"
    assert screen(violation=True, caused_collection=False).route == "causation_review"
    assert screen(method="unknown").route == "method_review"
    assert screen(collector="court").route == "judicial_review"
    assert screen(collector="unknown").route == "collector_review"
    args = dict(
        violation=True,
        caused_collection=True,
        substantial_infringement=False,
        exclusion_defeats_justice=True,
    )
    assert screen(**args).route == "needs_facts"
    assert screen(**args, exception_proved=True).route == "exception_review"
    for consent in (False, True, None):
        result = screen(**args, exception_proved=False, evidence_consent=consent)
        assert result.route == "exclusion_review" and "2009도10412" in result.references
        assert ("2010도2094" in result.references) == (consent is True)
    for k, v in [("substantial_infringement", True), ("exclusion_defeats_justice", False)]:
        assert screen(**{**args, k: v}, exception_proved=True).route == "exclusion_review"


def test_special_statute_before_private_balancing():
    recording = dict(collector="private", method="recording", evidence_consent=True)
    assert screen(**recording).route == "recording_review"
    special = screen(**recording, private_conversation_of_others=True, statutory_authority=False)
    assert special.route == "statutory_bar_review"
    assert {"tcp-4", "tcp-14"}.issubset(special.references) and "2010도12244" not in special.references
    private = screen(**recording, private_conversation_of_others=False)
    assert private.route == "balancing_review" and len(private.to_dict()["follow_up"]) == 2
    assert "2010도12244" in private.references


def test_chronology_and_separate_violation():
    assert screen(derivative={}).derivative_route == "needs_source_facts"
    assert screen(derivative={"later": False}).derivative_route == "prior_collection_review"
    assert (
        screen(derivative={"later": True, "relied_on_primary": False}).derivative_route
        == "independent_source_review"
    )
    assert (
        screen(derivative={"independently_lawful": False}).derivative_route == "new_violation_review"
    )


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({}, "needs_link_facts"),
        ({"voluntary": False}, "voluntariness_review"),
        ({"attenuated_or_broken": False}, "continuing_link_review"),
        ({"attenuated_or_broken": True}, "attenuation_review"),
        ({"attenuated_or_broken": True, "independently_lawful": False}, "new_violation_review"),
        ({"attenuated_or_broken": True, "later": None}, "needs_link_facts"),
    ],
)
def test_consent_or_later_voluntary_statement_alone_never_decides(changes, expected):
    args = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    args["derivative"].update(changes)
    result = screen(**args)
    assert result.route == "exclusion_review" and result.derivative_route == expected
    if not changes:
        assert len(result.to_dict()["follow_up"]) == 1


def test_options_not_used_as_verified_facts():
    assert "scope" in suggest("위법한 절차로 수집한 증거를 배제한다는 명문 규정")["issues"]
    assert "consent" not in suggest("혈액 채취에 동의했다")["issues"]
    assert "derivative" in suggest("2차적 증거의 증거능력이 있다")["issues"]
    assert not suggest("공판정에서 한 본인의 진술")["issues"]
    assert suggest("강압에 의한 진술")["cautions"]


def test_cli_join_and_pilot(monkeypatch, tmp_path, capsys):
    common = dict(release="r", question_id="q")
    q = dict(
        **common,
        schema="legal_choices.retrieval.v1",
        as_of=None,
        paper=dict(subject="형사소송법", year=2024),
        stem="위법수집증거",
        units=[dict(id="q:1", body="지문채취 PRIVATE")],
        original_key="SECRET",
    )
    c = dict(
        **common,
        schema="legal_choices.concept.v1",
        subject="형사소송법",
        concept_id="illegal",
        primary=True,
        ready=True,
    )
    pilot = dict(release="r", primary_issue={"q:1": "chronology"})
    report = audit([q], [c])
    assert report["date_review"] == 1 and "SECRET" not in str(report) and "PRIVATE" not in str(report)
    with pytest.raises(ValueError):
        audit([q], [dict(c, concept_id="hearsay")])
    with pytest.raises(ValueError):
        audit([q], [dict(c, release="other")])
    with pytest.raises(ValueError):
        compare_pilot(report, dict(pilot, release="other"))
    for name, value in (("q", q), ("c", c), ("p", pilot)):
        (tmp_path / name).write_text(json.dumps(value), encoding="utf-8")
    monkeypatch.setattr(
        "sys.argv",
        [
            "review",
            "audit",
            str(tmp_path / "q"),
            str(tmp_path / "c"),
            "--pilot",
            str(tmp_path / "p"),
            "--summary",
        ],
    )
    main()
    result = json.loads(capsys.readouterr().out)
    assert "rows" not in result and result["pilot"]["primary_issue_found"] == 1
    monkeypatch.setattr("sys.argv", ["review", "assess", str(EXAMPLE), "--graph"])
    main()
    assert json.loads(capsys.readouterr().out)["metadata"]["derivative_route"] == "needs_link_facts"
