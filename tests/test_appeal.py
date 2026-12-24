import json
from pathlib import Path

import pytest

from law_rag.reasoning.appeal import Appeal, STAGES
from law_rag.reasoning.integrated_choices import suggest
from law_rag.reasoning.integrated_evidence import assess
from law_rag.reasoning.legal_schema import LegalReasoningSchema

DATE = "2026-12-24"
ROOT = Path(__file__).resolve().parents[1] / "examples/legal_reasoning"


def case(name="appeal"):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))


def run(data):
    review = assess(**data)
    graph = review.graph()
    graph.validate()
    d = review.to_dict()
    assert d["admissibility"] is None and d["review_required"]
    assert LegalReasoningSchema.from_dict(graph.to_dict()).metadata["holds"] == d["holds"]
    for stage in review.screens.values():
        if isinstance(stage, Appeal):
            assert set(stage.references) <= stage.statutes.keys() | stage.precedents.keys()
    return review


def step(name, kind="appeal", **facts):
    return run(dict(as_of=DATE, appeal={"kind": kind, name: facts})).screens["appeal_" + name]


def test_integrated():
    d = case()
    r = run(d)
    assert d == case()
    assert r.holds == ("appeal_sentence.procedure_risk",)
    assert "defense.mandatory -> appeal_brief" in r.links
    assert "appeal_filing -> appeal_brief" in r.links
    clock = r.screens["appeal_filing"].periods["period"]
    assert (
        clock["within_period"]
        and clock["end"] == "2026-11-09"
        and clock["court_receipt"] == "2026-11-11"
    )
    brief = r.screens["appeal_brief"]
    assert [c["days"] for c in brief.periods.values()] == [14, 20, 10]
    assert brief.periods["reasons"]["nominal"] == "2026-12-07"
    assert "98도2111" in r.screens["appeal_sentence"].references
    d["appeal"]["sentence"]["after"]["amount"] = 12
    assert not run(d).holds
    del d["appeal"]["brief"]["counsel_notice"]
    assert run(d).holds == ("appeal_brief.needs_facts",)


@pytest.mark.parametrize("key", STAGES)
def test_missing(key):
    assert step(key, STAGES[key][1][0]).route == "needs_facts"


@pytest.mark.parametrize("date", [None, "2026-10-01", "2026-12-25"])
def test_date_window(date):
    d = case()
    d["as_of"] = date
    r = run(d)
    assert not r.screens and "appeal_filing.date_review" in r.holds


def test_pending_blocks_support():
    d = case("integrated_evidence")
    d["appeal"] = {"kind": "appeal", "standing": {}}
    assert run(d).to_dict()["stages"]["corroboration"]["route"] == "deferred"


@pytest.mark.parametrize("actor", ["relative", "counsel", "representative"])
def test_standing(actor):
    facts = dict(actor=actor, for_accused=True, interest=True, operative=True, no_bar=True)
    if actor != "representative":
        facts["no_opposition"] = False
    assert bool(step("standing", **facts).risks) == (actor != "representative")


def test_interest():
    assert step("standing", actor="prosecutor", operative=False).risks == ("operative",)
    assert step("standing", actor="recipient").risks == ("order",)
    assert not step("standing", "ordinary", actor="recipient").risks


def test_waiver():
    s = step(
        "withdrawal",
        actor="accused",
        action="waive",
        has_rep=True,
        rep_consent_or_exception=False,
        not_capital_or_life=False,
        form="oral_in_court",
        recorded=False,
        venue="appellate",
    )
    assert set(s.risks) == {
        "rep_consent_or_exception",
        "not_capital_or_life",
        "recorded",
        "venue_rule",
    }


def test_withdrawal():
    s = step(
        "withdrawal",
        actor="counsel",
        action="withdraw",
        express_consent=False,
        form="written",
        venue="original",
        before_transfer=False,
    )
    assert s.risks == ("express_consent", "before_transfer")
    assert "2015도7821" in s.references


@pytest.mark.parametrize("kind", ["appeal", "cassation", "formal"])
def test_clock(kind):
    f = dict(trigger_verified=True, written_original=True, extension=False)
    period = dict(start="2026-11-07", end="2026-11-17")
    s = step("filing", kind, period=period, **f)
    assert s.periods["period"]["weekend_adjusted"] == "2026-11-16"
    assert s.route == "needs_facts"
    assert step("filing", kind, period=dict(period, holidays=[]), **f).risks == ("period",)
    assert (
        step("filing", kind, period=dict(period, holidays=["2026-11-16"]), **f).route
        == "criteria_review"
    )
    assert step("filing", kind, period=dict(start="2026-10-01"), **f).route == "transition_review"
    assert step("filing", kind, extension=True).route == "extension_review"


@pytest.mark.parametrize("kind", ["appeal", "cassation"])
@pytest.mark.parametrize("present", [True, False])
def test_late_reasons(kind, present):
    facts = dict(
        notified=True,
        extension=False,
        in_petition=present,
        appellate_court=True,
        reasons=dict(start="2026-11-03", end="2026-11-24", holidays=[]),
    )
    if kind == "appeal":
        facts["official_inquiry"] = False
    s = step("brief", kind, **facts)
    assert bool(s.risks) != present
    assert s.findings["dismissal_exception"] is present
    assert not s.periods["reasons"]["within_period"]


def test_omission():
    facts = dict(
        notified=True,
        extension=False,
        in_petition=False,
        official_inquiry=True,
        reasons=dict(start="2026-11-03", holidays=[]),
        not_filed=True,
    )
    assert step("brief", **facts).route == "criteria_review"
    facts["official_inquiry"] = False
    assert step("brief", **facts).risks == ("reasons",)
    facts["reasons"]["start"] = "2026-12-21"
    assert step("brief", **facts).route == "needs_facts"
    with pytest.raises(ValueError):
        step("brief", "cassation", **facts)


def test_answer():
    answer = dict(start="2026-11-03", end="2026-11-20", holidays=[])
    assert step("brief", answer=answer).risks == ("answer",)
    s = step("brief", "cassation", answer=answer)
    assert not s.risks and not s.findings["answer_required"]


@pytest.mark.parametrize(
    "key",
    ["without_fault", "substantiated", "written_original", "simultaneous", "service_reviewed"],
)
def test_recovery(key):
    facts = dict(
        without_fault=True,
        substantiated=True,
        written_original=True,
        simultaneous=True,
        public_notice=True,
        service_reviewed=True,
        extension=False,
        period=dict(start="2026-12-01", end="2026-12-08"),
    )
    s = step("recovery", **facts)
    assert s.route == "criteria_review" and s.findings["stay"] == "by_order"
    facts[key] = False
    assert step("recovery", **facts).risks == (key,)


def test_partial():
    assert step("scope", part="separable").route == "outside_transfer"
    s = step("scope", part="inseparable", in_dispute=False, included=True)
    assert s.findings["transferred"] and s.route == "dispute_review"
    assert step("scope", part="challenged", included=False, affects=False).risks == ("affects",)


@pytest.mark.parametrize("ground", ["law", "change", "retrial", "fact", "sentence", "other"])
def test_cassation(ground):
    facts = dict(part="challenged", included=False, ground=ground)
    if ground == "law":
        facts["affects"] = True
    if ground in ("fact", "sentence"):
        facts.update(threshold=False, serious=True)
    s = step("scope", "cassation", **facts)
    if ground in ("fact", "sentence"):
        assert s.risks == ("threshold", "raised")
    assert (s.route == "criteria_review") == (ground in ("law", "change", "retrial"))


@pytest.mark.parametrize("changed", [True, False])
def test_remand(changed):
    s = step("remand", ground=True, changed=changed, charge_changed=False)
    assert bool(s.findings.get("binding_candidate")) != changed


@pytest.mark.parametrize("position", ["both", "prosecution"])
def test_prosecution(position):
    s = step("sentence", position=position)
    assert s.route == "prosecutor_scope_review" and "increase_candidate" not in s.findings


@pytest.mark.parametrize("position", ["defense", "prosecutor_for_accused"])
@pytest.mark.parametrize("kind", ["appeal", "cassation"])
def test_compare(kind, position):
    assert step("sentence", kind, position=position, simple=False).route == "whole_order_review"
    fine = dict(kind="fine", amount=1000000)
    prison = dict(kind="prison", amount=1)
    assert step(
        "sentence", kind, position=position, simple=True, before=fine, after=prison
    ).risks == ("no_increase",)
    assert not step(
        "sentence", kind, position=position, simple=True, before=prison, after=fine
    ).risks


def test_formal():
    facts = dict(
        position="defense",
        simple=True,
        before=dict(kind="fine", amount=500000),
        after=dict(kind="fine", amount=700000),
    )
    assert step("sentence", "formal", **facts, reasons_given=True).route == "criteria_review"
    assert step("sentence", "formal", **facts, reasons_given=False).risks == ("reasons_given",)
    assert step("sentence", **facts).risks == ("no_increase",)
    facts["after"] = dict(kind="prison", amount=1)
    assert step("sentence", "formal", **facts).risks == ("no_increase",)


def test_order():
    d = case("objection_order")
    r = run(d)
    assert "ruling.candidates -> appeal_challenge" in r.links
    assert r.screens["appeal_challenge"].risks == ("period",)
    d["appeal"] = dict(kind="appeal", filing={})
    assert "remedy_match" in run(d).screens["appeal_filing"].risks


@pytest.mark.parametrize(
    "kind,stay,days",
    [
        ("ordinary", "by_order", None),
        ("immediate", "statutory", 7),
        ("reappeal", "statutory", 7),
        ("preservation", "special_review", 3),
        ("judge", "by_order", 7),
        ("investigator", "by_order", None),
    ],
)
def test_challenge(kind, stay, days):
    facts = {}
    if days:
        facts["period"] = dict(start="2026-11-02", end="2026-11-06", holidays=[])
    if kind in ("judge", "investigator"):
        facts["subject"] = "seizure"
    s = step("challenge", kind, **facts)
    assert s.findings["default_stay"] == stay
    assert s.periods.get("period", {}).get("days") == days
    assert ("period" in s.risks) == (days == 3)


def test_judge_and_investigator():
    assert (
        step("challenge", "judge", subject="witness_cost").findings["default_stay"] == "statutory"
    )
    assert step("challenge", "judge", subject="other").risks == ("enumerated",)
    s = run(case("quasi_appeal")).screens["appeal_challenge"]
    assert "243-2" in s.references and not s.periods and "416" not in s.references


@pytest.mark.parametrize(
    "data",
    [
        {},
        {"kind": "appeal"},
        {"kind": "appeal", "brief": []},
        {"kind": "bogus", "scope": {}},
        {"kind": "formal", "brief": {}},
        {"kind": "investigator", "challenge": {"period": {}}},
        {"kind": "ordinary", "challenge": {"period": None}},
        {"kind": "immediate", "sentence": {}},
        {"kind": "appeal", "filing": {"trigger_verified": 1}},
        {"kind": "appeal", "scope": {"ground": "law"}},
        {
            "kind": "appeal",
            "filing": {
                "period": {"start": "2026-11-02", "warden": "2026-11-05", "end": "2026-11-04"}
            },
        },
        {"kind": "appeal", "filing": {"period": {"start": "2027-01-01"}}},
        {
            "kind": "appeal",
            "sentence": {
                "position": "defense",
                "simple": True,
                "before": {"kind": "fine", "amount": True},
            },
        },
        {"kind": "appeal", "sentence": {"position": "both", "simple": True}},
        {
            "kind": "appeal",
            "brief": {"reasons": {"start": "2026-11-10"}, "answer": {"start": "2026-11-01"}},
        },
    ],
)
def test_invalid(data):
    with pytest.raises(ValueError):
        assess(as_of=DATE, appeal=data)


def test_receipt_conflict():
    d = case()
    d["appeal"]["brief"]["forwarding"]["start"] = "2026-11-09"
    with pytest.raises(ValueError, match="receipt"):
        assess(**d)


@pytest.mark.parametrize(
    "text,topic,issue",
    [
        ("항소이유서 제출기간", "period", "brief"),
        ("공소기각 결정에 대한 즉시항고", "appeal", "challenge"),
        ("증거보전 기각결정에 항고", "appeal", "preservation"),
        ("상소 취하와 동의", "appeal", "withdrawal"),
        ("상고이유와 양형", "appeal", "cassation"),
        ("파기환송 후 재판", "appeal", "remand"),
        ("불이익 변경 금지", "worse", "direction"),
        ("약식명령에 대한 정식재판", "worse", "summary"),
    ],
)
def test_suggestions(text, topic, issue):
    d = suggest(text, "", "pmix", None)
    assert issue in d["modules"][topic]["issues"] and d["date_review"]


@pytest.mark.parametrize(
    "text", ["항소심 공판기일", "검찰항고", "불기소처분에 대한 항고", "증거동의", "60"]
)
def test_no_weak_anchor(text):
    assert not {"appeal", "worse", "period"}.intersection(
        suggest(text, "", "pmix", None)["modules"]
    )


def test_missing_rejection_and_invalid_receipt():
    s = step("sentence", position="prosecution_rejected", rejection_verified=False)
    assert s.route == "prosecutor_scope_review" and "rule" not in s.findings
    with pytest.raises(ValueError):
        step("filing", period={"start": "2026-11-15", "warden": "2026-11-20", "end": "2026-11-31"})
