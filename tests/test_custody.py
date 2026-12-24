import json
from pathlib import Path

import pytest

from law_rag.reasoning import custody as c
from law_rag.reasoning.integrated_choices import suggest
from law_rag.reasoning.integrated_evidence import assess
from law_rag.reasoning.legal_schema import FactStatus, LegalReasoningSchema
from tools.review_integrated_evidence import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/legal_reasoning/custody_interview.json"
PAIRS = json.loads(
    (ROOT / "evaluation/datasets/custody_propositions.json").read_text(encoding="utf-8")
)
NOW = c.CHECKED


def example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def screen(obj, arrest=None):
    result = c.assess(obj, NOW, arrest=arrest)
    result.graph().validate()
    return result


@pytest.mark.parametrize("row", PAIRS)
def test_proposition(row):
    result = assess(as_of=NOW, arrest=row.get("arrest"), detention=row.get("detention"))
    target = result.screens["detention" if "detention" in row else "arrest"]
    status = next(v.status for v in target.checks if v.key == row["check"])
    assert status == (FactStatus.SATISFIED if row["expected"] else FactStatus.UNSATISFIED), row[
        "question"
    ]


@pytest.mark.parametrize(
    "facts",
    [
        dict(arrest={"basis": "unknown", "notified": False}),
        dict(arrest={"basis": "warrant", "urgent": True}),
        dict(arrest={"basis": "emergency", "approval": 1}),
        dict(arrest={"basis": "quasi", "immediacy": True}),
        dict(arrest={"basis": "flagrant", "prompt_handover": False}),
        dict(detention={"outcome": "granted", "police_days": -1}),
        dict(detention={"outcome": "granted", "prosecutor_days": True}),
        dict(detention={"outcome": "pending", "elapsed_seconds": 4}),
        dict(detention={"outcome": "denied", "excluded_seconds": 2, "elapsed_seconds": 1}),
        dict(detention={"outcome": "not_requested"}),
        dict(detention={"outcome": "granted", "release_report": True}),
        dict(detention={"outcome": "granted", "extension_authorized": True}),
        dict(interview={"suspect": False, "silence": True}),
        dict(interview={"suspect": True, "video_notice": True}),
        dict(interview={"suspect": True, "counsel_allowed": False}),
        dict(interview={}, search={"basis": "warrant"}),
        dict(interview={}, collection={"method": "arrest", "collector": "investigator"}),
        dict(arrest={"basis": "warrant"}, search={"basis": "emergency_arrest"}),
        dict(arrest={"basis": "emergency"}, search={"basis": "warrant"}),
        dict(arrest={}, collection={"method": "arrest", "collector": "private"}),
        dict(interview={"as_of": NOW}),
    ],
)
def test_incompatible(facts):
    with pytest.raises((TypeError, ValueError)):
        assess(as_of=NOW, **facts)


@pytest.mark.parametrize("when", [None, "2026-10-01", "2026-12-25"])
def test_edition(when):
    result = assess(**dict(example(), as_of=when))
    assert result.to_dict()["route"] == "date_review" and not result.graph().nodes
    assert not result.screens


@pytest.mark.parametrize("basis", ["warrant", "flagrant", "quasi"])
def test_minor_and_notice(basis):
    r = screen(c.Arrest(basis=basis, minor=True, minor_exception=False, opportunity=False))
    assert set(r.risks) == {"minor_exception", "opportunity"}
    assert ("sign" in [v.key for v in r.checks]) == (basis == "quasi")


def test_emergency():
    r = screen(c.Arrest(basis="emergency", approval=False, written=False, flight=False))
    assert set(r.risks) == {"approval", "written"}
    assert next(v for v in r.checks if v.key == "risk").status == FactStatus.MISSING
    ar = c.Arrest(basis="emergency")
    release = screen(
        c.Detention(
            outcome="not_requested",
            release_prompt=True,
            police_applied=False,
            prosecutor_informed=False,
            release_report=False,
        ),
        ar,
    )
    assert release.risks == ("prosecutor_informed", "release_report")
    denied = screen(c.Detention(outcome="denied", release_prompt=False), ar)
    assert denied.risks == ("release",)
    late = screen(
        c.Detention(
            outcome="granted", elapsed_seconds=172801, excluded_seconds=0, release_prompt=False
        ),
        ar,
    )
    assert late.risks == ("request", "release")


@pytest.mark.parametrize("prompt", [None, False, True])
def test_handover(prompt):
    ar = c.Arrest(basis="flagrant", private=True, prompt_handover=prompt)
    d = screen(c.Detention(outcome="pending", elapsed_seconds=172801, excluded_seconds=1), ar)
    assert d.timing["start"] == ("handover" if prompt else None)
    assert d.timing["counted_seconds"] == (172800 if prompt else None)
    assert c.HANDOVER in d.references and "213-2" in d.references
    assert d.route == "needs_facts"


def test_missing_times():
    a = c.Arrest(basis="warrant")
    d = screen(c.Detention(outcome="pending", elapsed_seconds=180000), a)
    assert d.timing["counted_seconds"] is None and not d.risks
    assert not screen(c.Detention(outcome="pending")).timing
    r = screen(c.Detention(outcome="granted", prosecutor_days=14))
    assert next(x for x in r.checks if x.key == "prosecutor_period").status == FactStatus.MISSING
    assert (
        "extension_limit"
        in screen(
            c.Detention(
                outcome="granted", prosecutor_days=18, extension_days=11, extension_authorized=True
            )
        ).risks
    )


def test_suspect():
    assert screen(c.Interview()).route == "needs_facts"
    assert screen(c.Interview(suspect=False)).route == "status_review"
    assert screen(
        c.Interview(
            suspect=True, counsel_requested=True, counsel_allowed=False, restriction_justified=False
        )
    ).risks == ("restriction",)
    video = screen(
        c.Interview(
            suspect=True,
            video=True,
            video_notice=False,
            video_complete=False,
            video_sealed=False,
            replay_requested=True,
            replay_compliant=False,
        )
    )
    assert set(video.risks) == {"video_notice", "whole", "sealed", "replay"}


@pytest.mark.parametrize(
    "key", ["silence", "no_disadvantage", "use_warning", "assistance", "rights_recorded"]
)
def test_prior_gate(key):
    f = example()
    f["collection"] = dict(collector="investigator", method="questioning", violation=False)
    f["interview"]["silence"] = True
    assert assess(**f).screens["confession"].corroboration_route == "combined_weight_review"
    f["interview"][key] = None
    assert "interview.needs_facts" in assess(**f).holds
    f["interview"][key] = False
    r = assess(**f)
    assert "interview.conflict" in r.holds
    assert r.screens["confession"].corroboration_route == "deferred"
    f.pop("collection")
    assert "exclusion.needs_facts" in assess(**f).holds


def test_seizure():
    r = assess(
        as_of=NOW,
        arrest=dict(basis="emergency", urgent=False),
        search=dict(basis="emergency_arrest", lawful_arrest=True),
    )
    assert "arrest.conflict" in r.holds and "search" in r.screens
    r.graph().validate()


def test_cli(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["review", "assess", str(EXAMPLE), "--graph"])
    main()
    g = LegalReasoningSchema.from_dict(json.loads(capsys.readouterr().out))
    g.validate()
    d = g.metadata
    assert d["holds"] == ["interview.procedure_risk", "exclusion.exclusion_review"]
    assert d["stages"]["corroboration"]["route"] == "deferred"
    assert d["reference_modules"]["214-2"] == ["arrest", "detention"]
    assert d["review_required"] and d["admissibility"] is None
    assert [n.node_id for n in g.nodes].count("authority.214-2") == 1


@pytest.mark.parametrize(
    "text",
    [
        "피의자신문조서의 증거능력",
        "증인신문에 변호인이 참여한다",
        "긴급체포 후 48시간 이내에 압수한다",
        "구속적부심문조서의 증거능력",
        "재판장이 피고인에게 진술거부권을 고지한다",
    ],
)
def test_boundaries(text):
    assert not {"custody", "interview"}.intersection(suggest(text, "", "pmix", NOW)["order"])


def test_cues():
    d = suggest(
        "긴급체포 후 48시간 이내 구속영장 청구와 피의자에게 진술거부권을 고지하지 않은 자백",
        "",
        "pmix",
        NOW,
    )
    assert d["order"] == ["custody", "interview", "confession"]
    assert not d["date_review"]
