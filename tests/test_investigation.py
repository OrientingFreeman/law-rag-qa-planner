import json
from pathlib import Path

import pytest

from law_rag.reasoning import investigation as inv
from law_rag.reasoning.integrated_choices import suggest
from law_rag.reasoning.integrated_evidence import assess
from law_rag.reasoning.legal_schema import FactStatus, LegalReasoningSchema
from tools.review_integrated_evidence import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples/legal_reasoning"
NOW = inv.CHECKED
STOP = dict(
    grounds=True,
    identification=True,
    explained=True,
    free_to_decline=True,
    proportionate=True,
    belongings="none",
)
ESCORT = dict(
    basis="stop",
    accepted=True,
    free_to_leave=True,
    objective=True,
    counsel_requested=False,
    relocation_needed=True,
    destination_explained=True,
    contact=True,
    counsel_notice=True,
    station_seconds=21600,
)
TARGET = dict(targeted=True, investigative_act=True, voluntary_attendance=True)


def example(name="investigation"):
    return json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))


def review(**facts):
    r = assess(as_of=NOW, investigation=facts)
    r.graph().validate()
    return r.screens["investigation"]


def status(screen, key):
    return next(v.status for v in screen.checks if v.key == key)


@pytest.mark.parametrize("trigger", sorted(inv.TRIGGERS))
def test_deemed_start(trigger):
    facts = dict(source="report", suspicion=True, trigger=trigger, registered_immediately=False)
    r = review(opening=facts)
    assert r.findings == {"trigger": trigger, "opening": "started"}
    assert r.risks == ("booked",) and inv.COMMENCEMENT in r.references
    assert "started" not in facts
    r = assess(as_of=NOW, investigation={"opening": facts})
    assert ("arrest" in r.screens) == (trigger == "emergency_arrest")


def test_clue_alone():
    r = review(opening=dict(source="complaint", oral=True, documented=False))
    assert r.risks == ("documented",) and "237" in r.references
    assert not r.findings
    r = review(
        opening=dict(
            source="recognition", trigger="other", suspicion=True, started=True, recorded=False
        )
    )
    assert r.findings["opening"] == "started" and r.risks == ("recorded",)
    r = review(
        opening=dict(
            source="report",
            trigger="other",
            suspicion=False,
            started=False,
            preliminary_safeguards=True,
        )
    )
    assert r.findings["opening"] == "preliminary" and r.route == "criteria_review"


@pytest.mark.parametrize(
    "elapsed,expected", [(21599, True), (21600, True), (21601, False), (None, None)]
)
def test_police_time(elapsed, expected):
    r = review(stop=STOP, escort=dict(ESCORT, station_seconds=elapsed))
    assert (
        status(r, "six_hours")
        == {True: FactStatus.SATISFIED, False: FactStatus.UNSATISFIED, None: FactStatus.MISSING}[
            expected
        ]
    )
    assert ("six_hours" in r.risks) == (expected is False)
    assert "custody" not in r.findings


@pytest.mark.parametrize("fact", ["accepted", "free_to_leave"])
def test_liberty_not_resolved_by_clock(fact):
    r = assess(
        as_of=NOW,
        investigation=dict(stop=STOP, escort=dict(ESCORT, station_seconds=60, **{fact: False})),
    )
    assert "arrest.needs_facts" in r.holds
    assert r.screens["investigation"].findings["custody"] == "possible_arrest"
    assert r.screens["exclusion"].route == "needs_facts"


def test_escort_regimes_and_access():
    r = review(
        escort=dict(
            basis="investigation",
            accepted=True,
            objective=True,
            free_to_leave=True,
            counsel_requested=True,
            access_allowed=False,
        )
    )
    assert inv.SIX not in r.references and inv.COUNSEL in r.references
    assert r.risks == ("access",)
    assert review(escort=ESCORT).route == "needs_facts"
    assert review(stop=STOP, escort=ESCORT).route == "criteria_review"


def test_stop():
    assert review(stop=dict(STOP, identification=False)).route == "needs_facts"
    assert (
        inv.IDENTITY in review(stop=dict(STOP, identification=False, identity_known=True)).references
    )
    r = assess(as_of=NOW, investigation=dict(stop=dict(STOP, belongings="weapon")))
    assert "search" not in r.screens
    r = assess(
        as_of=NOW, investigation=dict(stop=dict(STOP, belongings="evidence", separate_basis=False))
    )
    assert "separate" in r.screens["investigation"].risks
    assert "search.needs_facts" in r.holds


@pytest.mark.parametrize("label", ["unknown", "witness", "preliminary", "suspect"])
def test_functional_status(label):
    r = assess(as_of=NOW, investigation=dict(questioning=dict(TARGET, label=label)))
    assert r.screens["investigation"].findings["status"] == "suspect"
    assert "interview.needs_facts" in r.holds
    assert r.to_dict()["reference_modules"][inv.custody.STATUS] == ["investigation", "interview"]
    assert [n.node_id for n in r.graph().nodes].count("authority.2011do8125") == 1


def test_witness():
    q = dict(targeted=False, voluntary_attendance=True, witness_video=True, video_consent=False)
    r = assess(as_of=NOW, investigation=dict(questioning=q))
    assert "interview" not in r.screens
    assert r.screens["investigation"].risks == ("video_consent",)
    assert "221" in r.screens["investigation"].references
    assert review(questioning=dict(label="witness")).findings["status"] == "unresolved"


def test_example_and_counterfactual():
    f = example()
    unmodified = json.dumps(f)
    r = assess(**f)
    assert json.dumps(f) == unmodified
    assert r.holds == ("investigation.procedure_risk", "arrest.needs_facts", "exclusion.needs_facts")
    assert r.screens["interview"].route == "criteria_review"
    assert r.screens["confession"].corroboration_route == "deferred"
    f["collection"]["violation"] = False
    assert "investigation.conflict" in assess(**f).holds
    f["investigation"]["escort"].update(free_to_leave=True, objective=True)
    f["investigation"]["questioning"]["voluntary_attendance"] = True
    r = assess(**f)
    assert not r.holds and r.screens["confession"].corroboration_route == "combined_weight_review"


@pytest.mark.parametrize(
    "agency,prior,opportunity,scheme,expected",
    [
        (True, False, False, True, "prosecution_review"),
        (True, True, True, False, "opportunity_review"),
        (False, False, False, True, "private_actor_review"),
        (True, False, False, False, "context_review"),
    ],
)
def test_entrapment(agency, prior, opportunity, scheme, expected):
    trap = dict(
        agency_link=agency, prior_intent=prior, opportunity_only=opportunity, induced_by_scheme=scheme
    )
    r = assess(as_of=NOW, investigation=dict(entrapment=trap))
    stage = r.screens["investigation"]
    assert stage.findings["entrapment"] == expected
    assert ("327" in stage.references) == (expected == "prosecution_review")
    assert r.screens["exclusion"].route == "needs_facts"
    assert r.to_dict()["admissibility"] is None


@pytest.mark.parametrize("basis,search", list(inv.SEARCH.items()))
def test_seizure_link(basis, search):
    r = assess(as_of=NOW, investigation=dict(body=dict(basis=basis)))
    assert r.screens["search"].classification == search
    assert "exclusion.needs_facts" in r.holds
    r.graph().validate()


@pytest.mark.parametrize(
    "key",
    [
        "breath_impossible",
        "consent_impossible",
        "direct_transfer",
        "immediate",
        "apparent_traces",
        "medical",
        "minimum",
    ],
)
def test_hospital_independent_conditions(key):
    f = example("emergency_blood")
    assert assess(**f).holds == ("search.procedure_risk", "exclusion.exclusion_review")
    f["search"].update(post_issued=True, post_prompt=True, collection={"violation": False})
    f["search"].pop("returned_immediately")
    assert not assess(**f).holds
    f["investigation"]["body"][key] = False
    r = assess(**f)
    assert "investigation.conflict" in r.holds
    assert r.screens["investigation"].route == "procedure_risk"


def test_consent_permit_and_urine():
    assert review(body=dict(basis="blood_consent", capable=False, personal_consent=True)).risks == (
        "capacity",
    )
    assert review(body=dict(basis="blood_permit", expert_authorized=False)).risks == ("permit",)
    r = review(body=dict(basis="urine_warrant", forced_move=True, transfer_necessary=False))
    assert r.risks == ("transfer_necessary",) and inv.URINE in r.references


def test_inspection_not_search():
    facts = dict(female=True, adult_woman=False, warrant_scope=True, minimum=True)
    r = review(
        body=dict(facts, basis="inspection", doctor=True, safeguards=True, substantial_reason=True)
    )
    assert not r.risks and "141" in r.references and "124" not in r.references
    r = review(body=dict(facts, basis="body_search"))
    assert r.risks == ("participant",) and "124" in r.references and "141" not in r.references


@pytest.mark.parametrize("when", [None, "2026-10-01", "2026-12-25"])
def test_edition(when):
    r = assess(**dict(example(), as_of=when))
    assert r.to_dict()["route"] == "date_review" and not r.graph().nodes


@pytest.mark.parametrize(
    "bad",
    [
        {"opening": {"trigger": "attendance", "started": False}},
        {"opening": {"trigger": "other", "registered_immediately": False}},
        {"opening": {"source": "report", "oral": True}},
        {"opening": {"source": "report", "started": False}, "questioning": TARGET},
        {"opening": {"source": "unknown", "started": "yes"}},
        {"escort": {"basis": "stop", "station_seconds": -1}},
        {"escort": {"basis": "stop", "station_seconds": True}},
        {"escort": {"basis": "investigation", "station_seconds": 0}},
        {"escort": {"access_allowed": True}},
        {"stop": {"belongings": "weapon", "separate_basis": True}},
        {"stop": {"identity_known": False}},
        {"questioning": {"video_consent": True}},
        {"questioning": dict(TARGET, witness_video=False)},
        {"questioning": {}, "body": {}},
        {"entrapment": {"prior_intent": True, "induced_by_scheme": True}},
        {"body": {"basis": "stored_blood", "personal_consent": False}},
        {"body": {"basis": "blood_warrant", "consent_impossible": True}},
        {"body": {"basis": "body_search", "female": True, "doctor": True}},
        {"body": {"basis": "urine_warrant", "forced_move": True}, "escort": {}},
        {"body": {"basis": "unknown", "medical": True}},
        {"stop": []},
        {"as_of": NOW},
        {"answer": 1},
    ],
)
def test_reject(bad):
    with pytest.raises((TypeError, ValueError)):
        assess(as_of=NOW, investigation=bad)


@pytest.mark.parametrize(
    "facts",
    [
        dict(investigation={"questioning": TARGET}, interview={"suspect": False}),
        dict(investigation={"questioning": {}}, interview={"suspect": True}),
        dict(investigation={"questioning": {"targeted": False}}, interview={}),
        dict(investigation={"opening": {"trigger": "emergency_arrest"}}, arrest={"basis": "flagrant"}),
        dict(
            investigation={"escort": {"accepted": False}},
            detention={"outcome": "pending", "elapsed_seconds": 10},
        ),
        dict(investigation={"body": {"basis": "stored_blood"}}, search={"basis": "warrant"}),
        dict(investigation={"body": {"basis": "emergency_blood"}}, collection={}),
        dict(investigation={"body": {"basis": "blood_consent"}}, statement={}),
        dict(investigation={"questioning": TARGET}, search={"basis": "warrant"}),
    ],
)
def test_inconsistent_link(facts):
    with pytest.raises(ValueError):
        assess(as_of=NOW, **facts)


@pytest.mark.parametrize("name", ["investigation", "emergency_blood"])
def test_cli(monkeypatch, capsys, name):
    monkeypatch.setattr("sys.argv", ["review", "assess", str(EXAMPLES / f"{name}.json"), "--graph"])
    main()
    g = LegalReasoningSchema.from_dict(json.loads(capsys.readouterr().out))
    g.validate()
    assert g.metadata["review_required"] and g.metadata["admissibility"] is None
    assert all(v["conditional"] for v in g.metadata["stages"].values())


@pytest.mark.parametrize(
    "text",
    [
        "피의자신문조서의 증거능력",
        "검사의 수사개시 범위",
        "혈액형 검사",
        "입건 전 조사 종결처분에 대한 재정신청",
        "구속 후 6시간",
        "고소 취소",
        "증인의 선서",
    ],
)
def test_weak_hints(text):
    assert "investigation" not in suggest(text, "불심검문에 관한 설명", "invest", None)["modules"]


def test_local_cues():
    d = suggest("임의동행 중 강제연행으로 취득한 위법수집증거", "", "pmix", None)
    assert d["order"] == ["investigation", "exclusion"] and d["date_review"]
    assert d["modules"]["investigation"]["trigger"] == "unit"
    assert (
        "station"
        not in suggest("강제연행으로 동행한 뒤 6시간 후 긴급체포", "", "invest", NOW)["modules"][
            "investigation"
        ]["issues"]
    )


def test_uncertain_status_not_a_violation():
    r = review(questioning=dict(TARGET, investigative_act=False))
    assert not r.risks and r.route == "status_review"
    with pytest.raises(ValueError):
        review(questioning=dict(TARGET, targeted=False))


def test_prosecution_issue_independent_of_exclusion():
    r = assess(
        as_of=NOW,
        investigation={
            "entrapment": dict(
                agency_link=True, prior_intent=False, opportunity_only=False, induced_by_scheme=True
            )
        },
        collection={"collector": "investigator", "method": "investigation", "violation": False},
    )
    assert r.holds == ("investigation.procedure_risk",)
    assert r.screens["exclusion"].route == "no_violation_reported"
