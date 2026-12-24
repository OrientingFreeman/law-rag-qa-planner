import json
from pathlib import Path

import pytest

from law_rag.reasoning.legal_schema import LegalReasoningSchema, ReviewStatus
from law_rag.reasoning.search_seizure import CHECKED, SearchReview, Seizure, assess
from law_rag.reasoning.search_seizure_choices import ISSUES, audit, compare_pilot, suggest
from tools.review_search_seizure import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples/legal_reasoning"
DIGITAL = json.loads((EXAMPLES / "search_digital.json").read_text(encoding="utf-8"))
EMERGENCY = json.loads((EXAMPLES / "search_emergency.json").read_text(encoding="utf-8"))
WARRANT = dict(DIGITAL, digital=None, collection=None)


def review(base=WARRANT, **changes):
    result = assess(Seizure(**{**base, **changes}))
    graph = result.graph()
    assert graph.metadata["review_required"] and graph.metadata["admissibility"] is None
    assert all(n.review_status == ReviewStatus.REVIEW_REQUIRED for n in graph.nodes)
    assert LegalReasoningSchema.from_dict(json.loads(graph.to_json())).to_json() == graph.to_json()
    return result


def keys(r):
    return {c.key for c in r.checks}


@pytest.mark.parametrize("when", [None, "2026-10-01", "2026-12-25"])
def test_date_holds_both_stages(when):
    r = review(DIGITAL, as_of=when)
    assert r.route == "date_review" and not r.checks and not r.references
    assert r.to_dict()["edition"] is r.exclusion_route is r.derivative_route is None


@pytest.mark.parametrize(
    "bad",
    [
        dict(as_of="2026-02-29"),
        dict(basis="police"),
        dict(necessary=1),
        dict(continued=True),
        dict(digital=[]),
        dict(digital={"offsite": "yes"}),
        dict(digital={"removal_justified": True}),
        dict(digital={"controller_checked": False}),
        dict(digital={"stopped": True}),
        dict(digital={"unrelated_found": True, "resumed": False, "separate_warrant": True}),
        dict(collection={"method": "other"}),
        dict(collection={"collector": "private"}),
        dict(collection={"as_of": CHECKED}),
        dict(collection={"violation": 1}),
        dict(collection={"derivative": {"later": False, "relied_on_primary": True}}),
        dict(notice_exception=True),
        dict(eligible_holder=True),
        dict(request_seconds=0),
        dict(basis="abandoned", digital={"offsite": True}),
        dict(basis="unknown", inventory=True),
        dict(basis="crime_scene", continued=True),
        dict(basis="voluntary", post_issued=True),
        dict(basis="emergency_arrest", seizure_seconds=True),
        dict(basis="emergency_arrest", seizure_seconds=-1),
        dict(basis="arrest_scene", continued=True, request_seconds=1.5),
        dict(basis="emergency_arrest", continued=True, seizure_seconds=10, request_seconds=9),
        dict(basis="arrest_scene", continued=False, post_issued=False),
        dict(basis="crime_scene", post_issued=True, returned_immediately=True),
    ],
)
def test_invalid_or_incompatible_facts(bad):
    with pytest.raises((TypeError, ValueError)):
        Seizure(**bad)


def test_unidentified_basis_and_notice():
    assert review({"as_of": CHECKED}).route == "needs_facts"
    assert review(notice=False, notice_exception=True).route == "criteria_review"
    assert review(notice=False).route == "needs_facts"
    assert review(notice=False, notice_exception=False).risks == ("notice_exception",)
    assert review(notice=False, notice_exception=True, participation=False).risks == ("participation",)


def test_relevance_and_conflicting_review():
    r = review(objective_link=False, personal_link=False, collection={"violation": False})
    assert r.risks == ("objective", "personal") and r.route == "conflict_review"
    assert r.exclusion_route == "no_violation_reported"
    assert review(within_scope=False, copy=False, presentation=False).risks == (
        "scope",
        "presentation",
        "copy",
    )


def test_digital_and_exclusion():
    r = review(DIGITAL)
    assert r.risks == ("separate_rights",) and r.route == "procedure_risk"
    assert (r.exclusion_route, r.derivative_route) == ("exclusion_review", "needs_link_facts")
    assert "2011모1839" in r.references and "2010도2094" in r.references
    assert "exclusion.secondary.attenuation" in keys(r)
    assert "authority.2011mo1839" in r.graph().to_json()
    assert review(DIGITAL, collection=None).exclusion_route == "needs_facts"


def test_separate_procedure_is_conditional():
    simple = dict(
        selected_only=True,
        safeguarded=True,
        offsite=False,
        unrelated_found=True,
        stopped=True,
        resumed=False,
    )
    r = review(digital=simple)
    assert r.route == "criteria_review" and not {"separate", "offsite_rights"} & keys(r)
    assert review(digital=dict(simple, resumed=True)).route == "needs_facts"
    r = review(digital=dict(simple, stopped=False, resumed=True, separate_warrant=False))
    assert r.risks == ("stop", "separate")
    r = review(
        digital=dict(simple, offsite=True, removal_justified=False, offsite_participation=False)
    )
    assert r.risks == ("removal", "offsite_rights")


def test_voluntary_scope_and_abandonment_are_distinct():
    r = review(
        dict(
            as_of=CHECKED,
            basis="voluntary",
            eligible_holder=True,
            voluntary=True,
            submitted_scope=False,
            digital={},
        )
    )
    assert "controller" in keys(r) and "post" not in keys(r) and r.risks == ("submitted",)
    assert {"2021도11170", "2016도348"} <= set(r.references)
    r = review(dict(as_of=CHECKED, basis="abandoned", digital={}, rights_relinquished=False))
    assert "2021도1181" in r.references and r.risks == ("abandoned",)
    assert not {"participation", "selection", "voluntary"} & keys(r)


@pytest.mark.parametrize(
    "t,req,expected",
    [
        (86400, 172800, ()),
        (86401, 172800, ("seizure",)),
        (86400, 172801, ("request",)),
        (86401, 172801, ("seizure", "request")),
    ],
)
def test_elapsed_from_arrest(t, req, expected):
    r = review(EMERGENCY, seizure_seconds=t, request_seconds=req)
    assert r.risks == expected and r.exclusion_route == "needs_facts"
    assert r.request_seconds == req
    assert r.route == ("procedure_risk" if expected else "criteria_review")


def test_application_is_distinct_from_request_and_issuance():
    assert review(EMERGENCY, prompt_application=False, request_seconds=172800).risks == (
        "application",
    )
    assert review(EMERGENCY, request_seconds=None).route == "needs_facts"
    r = review(EMERGENCY, request_seconds=170000, post_issued=False, returned_immediately=False)
    assert r.risks == ("post", "return") and "217" in r.references


def test_arrest_and_crime_scene_differ():
    scene = dict(as_of=CHECKED, basis="arrest_scene", continued=False)
    assert not {"seizure", "request", "post"} & keys(review(scene))
    assert review(scene, continued=True, request_seconds=172801).risks == ("request",)
    r = review(dict(as_of=CHECKED, basis="crime_scene", post_issued=False, returned_immediately=True))
    assert r.risks == ("post",) and "2024도10062" in r.references
    assert "prompt" in keys(r) and "217" not in r.references


def test_pilot_and_references():
    pilot = json.loads(
        (ROOT / "evaluation/datasets/search_seizure_review_pilot.json").read_text(encoding="utf-8")
    )
    assert len(pilot["primary_issue"]) == 56
    assert set(pilot["primary_issue"].values()) == set(ISSUES) | {None}
    for refs, _, _ in ISSUES.values():
        assert set(refs) <= SearchReview.statutes.keys() | SearchReview.precedents.keys()
    assert "2021도11170" in suggest("전자정보를 임의로 제출")["reference_candidates"]
    assert not suggest("쟁점 미상")["issues"]


def test_read_only_audit_and_cli(monkeypatch, capsys, tmp_path):
    q = dict(
        schema="legal_choices.retrieval.v1",
        release="r",
        question_id="q",
        stem="비공개",
        paper=dict(subject="형사소송법", year=2026),
        as_of=None,
        units=[dict(id="q:1", body="기밀 별건 정보")],
    )
    c = dict(
        schema="legal_choices.concept.v1",
        release="r",
        question_id="q",
        subject="형사소송법",
        concept_id="search",
        primary=True,
        ready=True,
    )
    report = audit([q], [c])
    assert report["date_review"] == 1 and "기밀" not in str(report) and "비공개" not in str(report)
    pilot = dict(release="r", primary_issue={"q:1": "unrelated"})
    assert compare_pilot(report, pilot)["primary_issue_found"] == 1
    with pytest.raises(ValueError):
        compare_pilot(report, dict(pilot, release="other"))
    files = []
    for name, data in [("q", q), ("c", c), ("p", pilot)]:
        path = tmp_path / name
        path.write_text(json.dumps(data), encoding="utf-8")
        files.append(str(path))
    monkeypatch.setattr("sys.argv", ["review", "audit", *files[:2], "--pilot", files[2], "--summary"])
    main()
    assert "rows" not in json.loads(capsys.readouterr().out)
    monkeypatch.setattr(
        "sys.argv", ["review", "assess", str(EXAMPLES / "search_emergency.json"), "--graph"]
    )
    main()
    assert json.loads(capsys.readouterr().out)["metadata"]["risks"] == ["request"]
