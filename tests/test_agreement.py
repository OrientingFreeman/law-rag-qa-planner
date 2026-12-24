import json
from pathlib import Path

import pytest

from law_rag.reasoning.agreement import CHECKED, Use, assess
from law_rag.reasoning.agreement_choices import audit, compare_pilot, suggest
from law_rag.reasoning.legal_schema import LegalReasoningSchema, ReviewStatus
from tools.review_agreement import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples/legal_reasoning"
PROOF = json.loads((EXAMPLES / "agreement.json").read_text(encoding="utf-8"))
IMPEACH = json.loads((EXAMPLES / "impeachment.json").read_text(encoding="utf-8"))
CONSENT = dict(PROOF["consent"], authentic=True)
VIDEO = dict(
    as_of=CHECKED,
    material="interview_video",
    purpose="refresh",
    lawful=True,
    voluntary=True,
    used_for_facts=False,
    at_hearing=True,
    memory_unclear=True,
    refresh_needed=True,
    prosecutor_requested=True,
    original_speaker_only=True,
)


def review(base=PROOF, **changes):
    result = assess(Use(**{**base, **changes}))
    graph = result.graph()
    assert graph.metadata["review_required"] and graph.metadata["admissibility"] is None
    assert all(n.review_status == ReviewStatus.REVIEW_REQUIRED for n in graph.nodes)
    assert LegalReasoningSchema.from_dict(json.loads(graph.to_json())).to_json() == graph.to_json()
    return result


@pytest.mark.parametrize("when", [None, "2026-10-01", "2026-12-25"])
def test_time_scope(when):
    result = review(IMPEACH, as_of=when)
    assert result.route == "date_review" and not result.references and not result.checks
    assert result.to_dict()["edition"] is None


@pytest.mark.parametrize(
    "invalid",
    [
        dict(as_of="2026-02-29"),
        dict(lawful=1),
        dict(purpose="conviction"),
        dict(material="film"),
        dict(consent=True),
        dict(consent={"mode": "yes"}),
        dict(consent={"authentic": 1}),
        dict(consent={"mode": "direct", "no_conflict": True}),
        dict(consent={"mode": "simplified", "prosecutor_agrees": False}),
        dict(consent={"mode": "absence", "withdrawal": "before_completion"}),
        dict(material="object", voluntary=False),
        dict(used_for_facts=False),
    ],
)
def test_invalid_inputs(invalid):
    with pytest.raises(ValueError):
        review(**invalid)


@pytest.mark.parametrize(
    "field", ["communicated_to_court", "no_conflict", "authentic", "prosecutor_agrees"]
)
def test_positive_consent_checks(field):
    assert review(consent={**CONSENT, field: False}).route == "route_not_met"
    assert review(consent={**CONSENT, field: None}).route == "needs_facts"


def test_consent_scope_timing_and_authority():
    assert review().route == "needs_facts"
    assert len(review().to_dict()["follow_up"]) == 1
    accepted = review(consent=CONSENT, as_of="2026-10-02")
    assert accepted.route == "consent_candidate"
    assert {"90도1303", "89도2366", "2004도4428", "99도2029"}.issubset(accepted.references)
    assert review(consent=dict(CONSENT, withdrawal="before_completion")).route == "withdrawn"
    assert review(consent=dict(CONSENT, withdrawal="unknown")).route == "needs_facts"
    assert review(consent=dict(CONSENT, scope="outside")).route == "outside_consent"
    assert review(consent=dict(CONSENT, scope="ambiguous")).route == "needs_facts"
    assert review(consent={"mode": "other_accused"}).route == "outside_consent"
    assert review(consent={"mode": "implied"}).route == "intent_review"
    assert review(consent=None).route == "needs_facts"
    assert review(material="oral", consent=CONSENT).route == "outside_consent"
    assert review(material="object", voluntary=None, consent=CONSENT).route == "scope_review"
    direct = dict(
        mode="direct",
        communicated_to_court=True,
        scope="whole",
        prosecutor_agrees=True,
        withdrawal="none",
        authentic=True,
    )
    assert review(material="object", voluntary=None, consent=direct).route == "consent_candidate"


@pytest.mark.parametrize(
    "mode,conditions",
    [
        ("absence", dict(accused_absent=True, absence_permitted=True, unrepresented_at_hearing=True)),
        ("simplified", dict(simplified_order=True, covered_by_special_rule=True, no_objection=True)),
    ],
)
def test_deemed_consent_is_conditional(mode, conditions):
    data = dict(mode=mode, scope="whole", authentic=True, **conditions)
    if mode == "absence":
        data["prosecutor_agrees"] = True
    assert review(consent=data).route == "consent_candidate"
    for field in conditions:
        assert review(consent={**data, field: None}).route == "needs_facts"
        assert review(consent={**data, field: False}).route == "route_not_met"


@pytest.mark.parametrize("base", [PROOF, IMPEACH, VIDEO])
@pytest.mark.parametrize("field", ["lawful", "voluntary"])
def test_consent_cannot_cure_other_defects(base, field):
    assert review(base, consent=CONSENT, **{field: False}).route == "exclusion_review"
    assert review(base, consent=CONSENT, **{field: None}).route == "needs_facts"


def test_same_document_different_use():
    assert review(IMPEACH).route == "impeachment_candidate"
    assert review(IMPEACH, purpose="proof", used_for_facts=True).route == "outside_consent"
    assert review(IMPEACH, used_for_facts=True).route == "proof_use_review"
    assert review(IMPEACH, used_for_facts=None).route == "needs_facts"
    assert review(IMPEACH, record_issue="general", material="oral").route == "impeachment_candidate"
    assert (
        review(IMPEACH, record_issue="general", material="object", voluntary=None).route
        == "outside_impeachment_rule"
    )


@pytest.mark.parametrize(
    "field",
    ["at_hearing", "hearsay_defect_only", "portions_identified", "opportunity_to_respond", "examined"],
)
def test_impeachment_safeguards(field):
    assert review(IMPEACH, **{field: False}).route == "route_not_met"
    assert review(IMPEACH, **{field: None}).route == "needs_facts"


@pytest.mark.parametrize(
    "field",
    [
        "at_hearing",
        "memory_unclear",
        "refresh_needed",
        "prosecutor_requested",
        "original_speaker_only",
    ],
)
def test_playback_limits(field):
    assert review(VIDEO, **{field: False}).route == "route_not_met"
    assert review(VIDEO, **{field: None}).route == "needs_facts"


def test_interview_video_is_scoped_to_memory_refresh():
    assert review(VIDEO).route == "refresh_candidate"
    assert review(VIDEO, material="document").route == "outside_playback"
    assert review(VIDEO, used_for_facts=True).route == "proof_use_review"
    assert review(IMPEACH, record_issue="general", material="interview_video").route == "video_review"
    assert review(material="interview_video", consent=CONSENT).route == "video_review"


def test_cli_and_versioned_pilot(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["review", "assess", str(EXAMPLES / "agreement.json"), "--graph"])
    main()
    assert json.loads(capsys.readouterr().out)["metadata"]["route"] == "needs_facts"
    common = dict(release="r", question_id="q")
    q = dict(
        **common,
        schema="legal_choices.retrieval.v1",
        paper=dict(subject="형사소송법", year=2026),
        as_of=CHECKED,
        stem="증거동의",
        units=[dict(id="q:1", body="비공개문구 조서의 일부에 대한 동의")],
        original_key="SECRET",
    )
    c = dict(
        **common,
        schema="legal_choices.concept.v1",
        concept_id="agreement",
        primary=True,
        ready=True,
        subject="형사소송법",
    )
    report = audit([q], [c])
    assert report["date_review"] == 0 and report["counts"] == {"partial": 1}
    assert "SECRET" not in str(report) and "비공개문구" not in str(report)
    assert not suggest("미분류", "탄핵증거의 어느 부분")["issues"]
    assert suggest("위법수집증거")["cautions"]
    pilot = dict(release="r", primary_issue={"q:1": "partial"})
    assert compare_pilot(report, pilot)["primary_issue_found"] == 1
    with pytest.raises(ValueError):
        compare_pilot(report, dict(pilot, release="old"))
    with pytest.raises(ValueError):
        audit([q], [dict(c, primary=False)])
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


def test_post_testimony_reversal_separate_from_denial():
    assert "2013도12507" in review(IMPEACH).references
    for base in (IMPEACH, PROOF):
        result = review(base, record_issue="post_testimony_reversal", consent=CONSENT)
        assert result.route == "record_procedure_review" and "2012도13665" in result.references
    with pytest.raises(ValueError):
        review(VIDEO, record_issue="post_testimony_reversal")
