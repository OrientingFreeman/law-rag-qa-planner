import json
import sys
from pathlib import Path

import pytest

from law_rag.reasoning import trial as t
from law_rag.reasoning.integrated_choices import suggest
from law_rag.reasoning.integrated_evidence import assess
from law_rag.reasoning.legal_schema import LegalReasoningSchema
from tools.review_integrated_evidence import main

ROOT = Path(__file__).resolve().parents[1] / "examples/legal_reasoning"
DATE = "2026-12-23"


def case(name="trial"):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))


def run(trial, **extras):
    r = assess(as_of=DATE, trial=trial, **extras)
    r.graph().validate()
    assert r.to_dict()["review_required"] and r.to_dict()["admissibility"] is None
    return r


def step(name, **facts):
    return run({name: facts}).screens[name]


def update(name, **kw):
    return step(name, **dict(case()["trial"][name], **kw))


def test_example():
    d = case()
    r = assess(**d)
    assert d == case()
    assert r.holds == ("disclosure.application_restriction", "examination.procedure_risk")
    assert r.screens["examination"].risks == ("disclosure_order",)
    assert r.screens["preparation"].periods["opinion"]["within_period"]
    assert r.to_dict()["reference_modules"]["266-4"] == ["disclosure", "examination"]
    d["trial"]["disclosure"]["complied"] = True
    assert not assess(**d).holds


@pytest.mark.parametrize("key", list(t.STAGES))
def test_empty_requests(key):
    assert step(key).route == "needs_facts"


@pytest.mark.parametrize(
    "bad",
    [
        "appointed",
        "notice",
        "silence",
        "confirmed",
        "designation",
        "counsel",
        "prosecutor",
        "issues",
    ],
)
def test_preparation(bad):
    assert bad in update("preparation", **{bad: False}).risks


def test_in_person_preparation():
    facts = case()["trial"]["preparation"]
    del facts["silence"]
    facts.update(present=False, not_summoned=True)
    assert step("preparation", **facts).route == "criteria_review"
    assert step("preparation", mode="written", after_first=True, needed=False).risks == ("needed",)


@pytest.mark.parametrize(
    "checked,route",
    [
        ("2026-11-11T08:59:59+09:00", "await_notice"),
        ("2026-11-11T00:00:00Z", "boundary_review"),
        ("2026-11-11T00:00:01+00:00", "pending_order"),
        (None, "needs_facts"),
    ],
)
def test_clock(checked, route):
    facts = dict(
        requester="counsel",
        item="list",
        response="silent",
        received="2026-11-09T09:00:00+09:00",
        checked=checked,
    )
    if route == "pending_order":
        facts["court"] = "pending"
    s = step("disclosure", **facts)
    assert s.route == route
    if checked:
        assert s.periods["notice"]["boundary"] == "2026-11-11T09:00:00+09:00"


@pytest.mark.parametrize("method", ["copy", "delivery", "inspect"])
def test_represented(method):
    s = step(
        "disclosure",
        requester="defendant",
        method=method,
        represented=True,
        item="list",
        response="refused",
        written=True,
        court="not_requested",
    )
    assert "list_refusal" in s.risks and ("inspection_only" in s.risks) == (method != "inspect")
    assert s.route == "disclosure_motion_review"


def test_material_restriction():
    s = step(
        "disclosure",
        requester="counsel",
        item="material",
        response="restricted",
        reason=False,
        written=False,
        court="denied",
    )
    assert s.risks == ("reason", "written") and "restricted_party" not in s.findings


@pytest.mark.parametrize("by", ["prosecutor", "defense", "court"])
def test_reverse(by):
    d = dict(
        requester="prosecutor",
        defense_claim=True,
        item="material",
        in_scope=True,
        response="refused",
        prior_refusal=True,
        prior_denied=True,
        court="ordered",
        heard=True,
        complied=False,
    )
    r = run(dict(disclosure=d, examination={"by": by}))
    assert r.screens["disclosure"].findings["restricted_party"] == "defense"
    assert ("disclosure_order" in r.screens["examination"].risks) == (by == "defense")
    d.update(prior_denied=False)
    assert step("disclosure", **d).findings["reciprocal_refusal"] == "review_available"


@pytest.mark.parametrize("ground", sorted(t.MANDATORY))
def test_required(ground):
    s = step(
        "defense",
        grounds=[ground],
        appointment="none",
        pronouncement_only=False,
        counsel_present=False,
    )
    assert s.route == "mandatory_defense_review" and t.COUNSEL in s.references
    assert {"appointment_missing", "missing_counsel"}.issubset(s.risks)


def test_pronouncement():
    d = case()["trial"]
    d["defense"]["counsel_present"] = False
    d["attendance"].update(phase="pronouncement", prosecutor=False)
    assert not run({k: d[k] for k in ("defense", "attendance")}).holds
    d["attendance"]["phase"] = "hearing"
    assert "defense.mandatory_defense_review" in run(d).holds


def test_appointment_and_conflict():
    assert (
        "unmet_request"
        in step("defense", grounds=[], appointment="none", poverty_requested=True).risks
    )
    assert (
        "protection_conflict"
        in step(
            "defense", grounds=[], appointment="protective", protection_needed=True, opposed=True
        ).risks
    )
    assert "conflict_free" in update("defense", conflict_free=False).risks


@pytest.mark.parametrize("phase", ["identification", "hearing", "pronouncement"])
def test_permission(phase):
    s = step(
        "attendance",
        phase=phase,
        present=False,
        prosecutor=True,
        exception="permission",
        eligible=True,
        permitted=True,
    )
    assert ("personal_appearance" in s.risks) == (phase != "hearing")


@pytest.mark.parametrize(
    "mode,facts,ref",
    [
        ("petty", dict(minor_penalty=True), "277"),
        ("clear", dict(dismissal_clear=True), "277"),
        ("refusal", dict(detained=True, transport=True, heard=True), "277-2"),
        ("appeal", dict(resummoned=True, unjustified=True), "365"),
        ("formal", dict(requested_trial=True, resummoned=True, unjustified=True), "458"),
    ],
)
def test_exceptions(mode, facts, ref):
    s = step("attendance", phase="hearing", present=False, prosecutor=True, exception=mode, **facts)
    assert s.route == "criteria_review" and ref in s.references
    facts[next(iter(facts))] = False
    assert step("attendance", present=False, exception=mode, **facts).risks


def test_presence_not_deemed_consent():
    tr = case()["trial"]
    tr["attendance"].update(
        present=False, exception="petty", minor_penalty=True, representative=False
    )
    usage = dict(
        purpose="proof",
        material="document",
        lawful=True,
        voluntary=True,
        consent=dict(
            mode="absence",
            scope="whole",
            authentic=True,
            prosecutor_agrees=True,
            absence_permitted=True,
        ),
    )
    r = run(tr, use=usage)
    assert r.screens["agreement"].route == "route_not_met"
    usage["consent"]["unrepresented_at_hearing"] = True
    with pytest.raises(ValueError):
        run(tr, use=usage)


def test_hearing():
    assert (
        "early_permission"
        in update("hearing", questioned=True, after_exam=False, early_permission=False).risks
    )
    assert (
        "final_words"
        in update("hearing", closing=True, prosecution_opinion=True, final_words=False).risks
    )
    r = run({"hearing": {"first": True}}, prosecution={"charge": {"served": False}})
    assert "copy" in r.screens["hearing"].risks


@pytest.mark.parametrize("reason", ["illness", "incapacity"])
def test_stop(reason):
    s = step(
        "continuity",
        reason=reason,
        exception="none",
        consulted=True,
        stayed=True,
        recovered=False,
        judge_changed=False,
    )
    assert s.route == "suspension_review"
    assert (
        step(
            "continuity", reason=reason, exception="clear", clear_result=True, judge_changed=False
        ).route
        == "criteria_review"
    )


def test_renewal():
    assert (
        "renewed"
        in step(
            "continuity", reason="none", judge_changed=True, pronouncement_only=False, renewed=False
        ).risks
    )
    assert (
        step("continuity", reason="none", judge_changed=True, pronouncement_only=True).route
        == "criteria_review"
    )


def test_simplified():
    d = case("simplified")
    r = assess(**d)
    assert r.screens["agreement"].route == "consent_candidate"
    assert r.holds == ("confession.no_independent_support",)
    assert "297-2" in r.screens["examination"].references
    d["trial"]["simplified"]["no_objection"] = False
    assert assess(**d).screens["agreement"].route == "route_not_met"


@pytest.mark.parametrize(
    "key,value",
    [
        ("jury", True),
        ("court_confession", False),
        ("same_count", False),
        ("cancellation_ground", True),
        ("jury", None),
    ],
)
def test_no_shortcut(key, value):
    d = case("simplified")
    d["trial"]["simplified"][key] = value
    r = assess(**d)
    assert r.screens["agreement"].route != "consent_candidate"
    assert r.screens["confession"].corroboration_route == "deferred"


def test_cancellation():
    d = case("simplified")
    f = d["trial"]["simplified"]
    del f["covered"], f["no_objection"], d["trial"]["examination"]
    f.update(
        state="cancelled",
        heard=True,
        cancellation_ground=True,
        renewed=False,
        renewal_unopposed=False,
    )
    r = assess(**d)
    assert "renewal_unopposed" in r.screens["simplified"].risks
    assert r.screens["agreement"].route == "route_not_met"
    d["use"]["consent"]["simplified_order"] = True
    with pytest.raises(ValueError):
        assess(**d)


@pytest.mark.parametrize(
    "delay,excuse,route",
    [
        (True, None, "criteria_review"),
        (None, True, "criteria_review"),
        (False, False, "procedure_risk"),
        (None, False, "needs_facts"),
    ],
)
def test_late(delay, excuse, route):
    assert update("examination", no_substantial_delay=delay, excused=excuse).route == route


def test_examination():
    assert (
        "response"
        in update("examination", examined=True, order=True, method=True, response=False).risks
    )
    assert "ruled" in update("examination", ruled=False).risks
    assert update("examination", intentional_delay=True).route == "delay_review"


def test_cross():
    d = case("cross_examination")
    r = assess(**d)
    assert (
        r.holds == ("witness.cross_review", "hearsay.not_met")
        and t.CROSS in r.screens["witness"].references
    )
    d["trial"]["witness"]["cross"] = True
    assert not assess(**d).holds
    d["reported"]["cross_opportunity"] = False
    with pytest.raises(ValueError):
        assess(**d)


@pytest.mark.parametrize("mode", ["video", "screen"])
def test_privilege_and_protection(mode):
    s = step(
        "witness",
        mode=mode,
        protection=False,
        privilege="professional",
        warned=False,
        secrecy=True,
        refused=True,
        explained=True,
    )
    assert s.route == "privilege_review" and set(s.risks) == {"protection", "warned"}
    assert {"149", "160", "165-2"}.issubset(s.references)


@pytest.mark.parametrize("when", [None, "2026-10-01", "2026-12-25"])
def test_dates(when):
    r = assess(**dict(case(), as_of=when))
    assert r.to_dict()["route"] == "date_review" and not r.graph().nodes


@pytest.mark.parametrize(
    "bad",
    [
        {},
        [],
        {"nonexistent": {}},
        {"defense": {"grounds": ["arrest"]}},
        {"hearing": {"first": "yes"}},
        {"preparation": {"mode": "written", "present": True}},
        {"defense": {"appointment": "none", "counsel_present": True}},
        {"defense": {"pronouncement_only": 1}, "attendance": {"phase": "pronouncement"}},
        {"attendance": {"phase": "pronouncement"}, "witness": {}},
        {"attendance": {"present": False}, "witness": {"mode": "removal"}},
        {"attendance": {"present": True, "exception": "none"}},
        {"examination": {"by": "court", "late": True}},
        {"preparation": {"closed": False}, "examination": {"by": "defense", "late": True}},
        {
            "disclosure": {
                "requester": "counsel",
                "response": "silent",
                "received": "2026-11-11T11:00:00",
            }
        },
        {
            "disclosure": {
                "requester": "counsel",
                "response": "silent",
                "received": "2026-12-25T01:00+09:00",
            }
        },
        {
            "disclosure": {
                "requester": "counsel",
                "response": "silent",
                "received": "2026-12-21T12:00+09:00",
                "checked": "2026-12-21T10:00+09:00",
            }
        },
        {"simplified": {"state": "ordinary", "covered": True}},
    ],
)
def test_invalid(bad):
    with pytest.raises(ValueError):
        run(bad)


@pytest.mark.parametrize("name", ["trial", "simplified", "cross_examination"])
def test_cli(name, capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["review", "assess", str(ROOT / (name + ".json")), "--graph"])
    main()
    g = LegalReasoningSchema.from_dict(json.loads(capsys.readouterr().out))
    g.validate()
    assert g.metadata["admissibility"] is None and g.metadata["review_required"]


def test_cues():
    d = suggest(
        "간이공판절차의 결정과 증거동의, 필요적 변호사건의 변호인 없이 개정", "", "pmix", None
    )
    assert {"simple", "lawyer", "agreement"}.issubset(d["order"]) and d["date_review"]
    for text in ["검사와 피고인", "법원에 신청했다", "제출한 자료", "증거를 조사하였다"]:
        assert not suggest(text, "", "pmix", None)["order"]


def test_unexamined_proof_deferred():
    d = case("integrated_evidence")
    d["trial"] = {"examination": {"by": "court", "examined": False, "objection": False}}
    r = assess(**d)
    assert r.holds == ("examination.unexamined_review",)
    assert r.screens["confession"].corroboration_route == "deferred"


def test_denial_does_not_become_consent():
    d = case("simplified")
    d["trial"]["simplified"]["jury"] = True
    d["use"]["consent"]["simplified_order"] = True
    r = assess(**d)
    assert r.screens["agreement"].route == "needs_facts"
    assert "simplified.jury_exclusion_review" in r.holds
    assert d["use"]["consent"]["simplified_order"] is True
