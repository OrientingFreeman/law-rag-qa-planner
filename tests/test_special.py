import json
from pathlib import Path

import pytest

from law_rag.reasoning.integrated_choices import suggest
from law_rag.reasoning.integrated_evidence import assess
from law_rag.reasoning.legal_schema import LegalReasoningSchema
from law_rag.reasoning.special import GROUNDS, STAGES, Special

DATE = "2026-12-24"
ROOT = Path(__file__).resolve().parents[1] / "examples/legal_reasoning"


def case(name):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))


def run(data):
    review = assess(**data)
    graph = review.graph()
    graph.validate()
    d = review.to_dict()
    assert d["admissibility"] is None and d["review_required"]
    assert LegalReasoningSchema.from_dict(graph.to_dict()).metadata["holds"] == d["holds"]
    for stage in review.screens.values():
        if isinstance(stage, Special):
            assert set(stage.references) <= stage.statutes.keys() | stage.precedents.keys()
    return review


def step(name, **facts):
    return run(dict(as_of=DATE, special={name: facts})).screens[name]


def example(name, key, **kw):
    return step(key, **dict(case(name)["special"][key], **kw))


@pytest.mark.parametrize("name", STAGES)
def test_empty_stages(name):
    s = step(name)
    assert s.route == "needs_facts" and s.to_dict()["follow_up"]


@pytest.mark.parametrize("date", [None, "2026-09-30", "2026-12-25"])
def test_date_window(date):
    r = run(dict(case("summary_order"), as_of=date))
    assert not r.screens and "formal.date_review" in r.holds


def test_retrial_history():
    d = case("retrial")
    r = run(d)
    assert d == case("retrial")
    assert r.holds == ("rehearing.procedure_risk",)
    assert "opening -> rehearing.opening_final" in r.links
    assert r.screens["rehearing"].risks == ("no_increase",)
    assert "439" in r.screens["rehearing"].references
    assert "368" not in r.screens["rehearing"].references
    assert not r.screens["retrial"].findings["automatic_stay"]
    d["special"]["rehearing"]["after"]["amount"] = 8
    assert not run(d).holds


def test_prior():
    prior = dict(kind="conviction", final=True, same_person=True, relation="same")
    d = case("retrial")
    del d["special"]["retrial"]["target"], d["special"]["retrial"]["final"]
    d["judgment"] = {"prior": prior}
    r = run(d)
    assert r.screens["retrial"].findings["target"] == "conviction"
    assert "prior.final -> retrial" in r.links
    d["special"]["retrial"]["final"] = False
    with pytest.raises(ValueError):
        assess(**d)


@pytest.mark.parametrize("i,ground", list(enumerate(GROUNDS, 1)))
def test_ground_number(i, ground):
    assert step("retrial", ground=ground).findings["number"] == i


@pytest.mark.parametrize("ground", GROUNDS)
def test_dismissal_limits(ground):
    s = step("retrial", target="cassation_rejected", ground=ground, no_lower_retrial=True)
    assert ("limited_ground" in s.risks) == (
        ground not in ("forgery", "false_testimony", "official_crime")
    )


@pytest.mark.parametrize(
    "fact", ["no_negligence", "reasonable_doubt", "combined", "original_court", "final", "benefit"]
)
def test_evidence_safeguards(fact):
    assert fact in example("retrial", "retrial", **{fact: False}).risks


@pytest.mark.parametrize("novelty", ["available", "considered"])
def test_not_new(novelty):
    assert "new" in example("retrial", "retrial", novelty=novelty).risks


def test_reduction_and_constitution():
    assert "qualifying_relief" in example("retrial", "retrial", relief="reduction").risks
    assert (
        "retroactive"
        in step("retrial", ground="unconstitutional", penal_basis=True, retroactive=False).risks
    )


@pytest.mark.parametrize("proof", ["criminal", "unavailable", "insufficient", "civil"])
def test_substitute(proof):
    facts = dict(ground="false_testimony", basis=True, proof=proof)
    if proof == "unavailable":
        facts["substitute"] = True
    assert ("proof_basis" in step("retrial", **facts).risks) == (proof in ("civil", "insufficient"))


def test_official():
    facts = dict(
        ground="official_crime",
        official_link=True,
        charged_before=True,
        court_unaware=False,
        proof="criminal",
    )
    assert set(step("retrial", actor="convicted", induced=True, **facts).risks) == {
        "court_unaware",
        "prosecutor_only",
    }
    assert step("retrial", actor="prosecutor", **facts).risks == ("court_unaware",)


@pytest.mark.parametrize(
    "repeat", ["withdrew_self", "withdrew_other", "merits_denied", "form_denied"]
)
def test_repeat(repeat):
    s = step("retrial", actor="family", death_or_disability=False, repeat=repeat)
    assert "death_or_disability" in s.risks
    assert ("repeat_allowed" in s.risks) == (repeat in ("withdrew_self", "merits_denied"))


@pytest.mark.parametrize("target", ["acquittal", "procedural", "summary", "immediate"])
def test_eligible(target):
    args = {} if target in ("acquittal", "procedural") else dict(conviction_effect=False)
    assert step("retrial", target=target, **args).risks


@pytest.mark.parametrize(
    "decision", ["form_denial", "merits_denial", "grant", "competing_appeal", "competing_cassation"]
)
def test_opening_appeal(decision):
    d = dict(
        as_of=DATE, special=dict(opening=dict(claimant_died=False, heard=True, decision=decision))
    )
    assert run(d).screens["opening"].findings["immediate_under_437"] == (
        decision != "competing_cassation"
    )
    d["appeal"] = dict(kind="immediate", challenge={})
    if decision == "competing_cassation":
        with pytest.raises(ValueError):
            assess(**d)
    else:
        assert "special decision -> appeal_challenge" in run(d).links


def test_death_and_defense():
    assert step("opening", claimant_died=True).route == "termination_review"
    d = case("retrial")
    d["trial"] = dict(
        defense=dict(
            grounds=["other_detention"],
            appointment="mandatory",
            conflict_free=True,
            counsel_present=False,
            pronouncement_only=False,
        )
    )
    d["special"]["rehearing"] = dict(
        status="deceased",
        same_case=True,
        partial_joint=False,
        special_pardon=True,
        result="acquittal",
        publication_declined=False,
        published=False,
        replacement_final=True,
    )
    s = run(d).screens["rehearing"]
    assert set(s.risks) == {"published", "counsel_present"} and "2011도1932" in s.references
    d["special"]["rehearing"]["counsel_present"] = True
    with pytest.raises(ValueError):
        assess(**d)


@pytest.mark.parametrize("decision", ["grant", "merits_denial", "form_denial"])
def test_opening_required(decision):
    d = case("retrial")
    facts = dict(decision=decision, claimant_died=False, heard=True)
    if decision == "grant":
        facts["opening_final"] = False
    d["special"]["opening"] = facts
    with pytest.raises(ValueError, match="opening"):
        assess(**d)


def test_whole_and_partial():
    assert step("rehearing", result="conviction", simple=False).route == "whole_order_review"
    assert step("rehearing", partial_joint=True).route == "joint_scope_review"
    assert step("rehearing", same_case=False).risks == ("same_case",)


@pytest.mark.parametrize("adverse", [True, False])
def test_extraordinary_judgment(adverse):
    d = case("extraordinary")
    d["special"]["extraordinary"]["adverse"] = adverse
    r = run(d)
    s = r.screens["extraordinary"]
    assert s.findings["affects_accused"] is adverse and not r.holds
    assert s.findings["candidate"] == ("retry_case" if adverse else "quash_part")
    assert "authority.2018o2" in {n.node_id for n in r.graph().nodes}


@pytest.mark.parametrize("ground", ["procedure", "unfounded", "fact_only"])
def test_extraordinary_scope(ground):
    s = step("extraordinary", actor="prosecutor", inquiry="merits", ground=ground)
    assert {"scope", "authority"} <= set(s.risks)
    assert ("law_error" in s.risks) == (ground == "fact_only")
    assert not s.findings.get("affects_accused")


def test_summary_example():
    d = case("summary_order")
    r = run(d)
    assert d == case("summary_order")
    assert r.holds == ("appeal_sentence.procedure_risk",)
    assert r.screens["formal"].findings["original_effect"] == "lapsed"
    assert r.screens["formal"].periods["period"]["end"] == "2026-11-11"
    assert "2005모552" in r.screens["formal"].references
    assert r.screens["appeal_sentence"].risks == ("reasons_given",)
    d["appeal"]["sentence"]["reasons_given"] = True
    assert not run(d).holds
    d["appeal"]["sentence"] = {"position": "prosecution"}
    with pytest.raises(ValueError):
        assess(**d)


def test_old_path_prison_receipt():
    filing = dict(
        period=dict(start="2026-11-04", warden="2026-11-11", end="2026-11-13", holidays=[]),
        extension=False,
        written_original=True,
        trigger_verified=True,
    )
    d = dict(as_of=DATE, appeal=dict(kind="formal", filing=filing))
    assert not run(d).holds
    del filing["period"]["warden"]
    assert run(d).screens["appeal_filing"].risks == ("period",)


@pytest.mark.parametrize("p", ["detention", "prison", "other"])
def test_ineligible_summary(p):
    assert step("summary", penalty=p).route == "ordinary_trial_review"


@pytest.mark.parametrize("source", ["summary", "immediate"])
@pytest.mark.parametrize("state", ["waived", "expired", "withdrawn", "rejected"])
def test_finality(source, state):
    facts = dict(source=source, state=state, actor="accused")
    if state == "withdrawn":
        facts["before_judgment"] = True
    if state == "rejected":
        facts["rejection_final"] = True
    unresolved = (source, state) in (("summary", "waived"), ("immediate", "rejected"))
    if not unresolved:
        facts["all_resolved"] = True
    s = step("formal", **facts)
    assert (s.findings["original_effect"] == "unresolved") == unresolved
    if source == "summary" and state == "waived":
        assert s.risks == ("waiver",)


def test_immediate():
    d = case("immediate_trial")
    r = run(d)
    assert r.holds == ("confession.immediate_exception",)
    assert r.screens["confession"].procedure == "immediate"
    assert "immediate-10" in r.screens["immediate"].references
    d["special"] = dict(summary=case("summary_order")["special"]["summary"])
    assert run(d).holds == ("confession.no_independent_support",)


def test_immediate_exclusion():
    d = case("immediate_trial")
    d["statement"]["voluntary"] = False
    assert run(d).screens["confession"].route == "exclusion_review"
    d["statement"]["procedure"] = "trial"
    with pytest.raises(ValueError):
        assess(**d)


def test_immediate_formal():
    d = case("immediate_trial")
    d["special"]["formal"] = dict(
        state="accepted",
        actor="accused",
        to_chief=True,
        forwarded=True,
        extension=False,
        period=dict(start="2026-11-02", end="2026-11-09"),
        transfer=dict(start="2026-11-10", end="2026-11-17"),
    )
    r = run(d)
    assert r.holds == ("confession.no_independent_support",)
    assert r.screens["formal"].findings["original_effect"] == "pending"
    assert r.screens["confession"].procedure == "trial"
    assert "2017도10368" in r.screens["formal"].references


@pytest.mark.parametrize(
    "doc",
    [
        dict(form="police_record", original="accused"),
        dict(form="document", document={"kind": "statement", "outside_investigation": True}),
    ],
)
def test_hearsay_exceptions(doc):
    d = case("immediate_trial")
    del d["statement"]
    d["reported"] = dict(doc, purpose="truth", consent=False)
    r = run(d)
    assert r.holds == ("hearsay.immediate_exception",)
    assert not any(c.key == "accepted" for c in r.screens["hearsay"].checks)
    d["as_of"] = DATE
    assert not run(d).screens


def test_no_general_hearsay_exception():
    d = case("immediate_trial")
    del d["statement"]
    d["reported"] = dict(
        form="police_record", original="other", purpose="truth", consent=False, lawful=False
    )
    assert run(d).screens["hearsay"].route == "not_met"
    d["reported"] = dict(form="document", purpose="truth", document=dict(kind="statement"))
    assert run(d).screens["hearsay"].route == "document_scope_review"


def test_immediate_boundaries():
    assert (
        step("immediate", penalty="fine", amount=200001, referred=True).route
        == "rejection_referral_review"
    )
    assert not step("immediate", penalty="fine", amount=200000, mode="absent").risks
    assert step("immediate", penalty="detention", mode="absent", permitted=False).risks == (
        "permitted",
    )
    assert step("immediate", mode="papers", paper_basis=False).risks == ("paper_basis",)
    assert step(
        "formal",
        source="immediate",
        actor="chief",
        state="filed",
        approved=False,
        favorable=False,
        to_judge=False,
    ).risks == ("favorable", "approved", "to_judge")


@pytest.mark.parametrize(
    "special",
    [
        {},
        [],
        {"retrial": []},
        {"unsupported": {}},
        {"summary": {}, "immediate": {}},
        {"retrial": {}, "extraordinary": {}},
        {"immediate": {"amount": True, "penalty": "fine"}},
        {"immediate": {"penalty": "detention", "amount": 1000}},
        {"extraordinary": {"actor": "accused", "adverse": True}},
        {"summary": {"prosecutor": 1}},
        {"retrial": {"ground": "forgery", "relief": "acquittal"}},
        {"formal": {"source": "summary", "actor": "chief"}},
        {"summary": {}, "formal": {"source": "immediate"}},
        {"summary": {"penalty": "detention"}, "formal": {}},
        {
            "formal": {
                "source": "immediate",
                "actor": "accused",
                "state": "filed",
                "period": {"start": "2026-11-08", "end": "2026-11-11"},
                "transfer": {"start": "2026-11-09"},
            }
        },
        {
            "formal": {
                "source": "summary",
                "actor": "prosecutor",
                "state": "filed",
                "period": {"start": "2026-11-08", "warden": "2026-11-11"},
            }
        },
    ],
)
def test_reject(special):
    with pytest.raises(ValueError):
        assess(as_of=DATE, special=special)


@pytest.mark.parametrize(
    "text,module,issue",
    [
        ("검찰총장의 비상상고 신청", "special", "extraordinary"),
        ("재심 개시 결정", "retrial", "opening"),
        ("재심의 불이익변경금지와 집행유예", "retrial", "sentence"),
        ("즉결심판에서의 자백", "special", "evidence"),
        ("약식명령에 대한 정식재판을 청구", "special", "formal"),
        ("제420조 제5호", "retrial", "new"),
    ],
)
def test_topics(text, module, issue):
    d = suggest(text, "", "pmix", None)
    assert issue in d["modules"][module]["issues"] and d["date_review"]


@pytest.mark.parametrize(
    "text", ["약식 기재", "형사보상", "상고심 판결", "심판대상", "자백의 보강"]
)
def test_weak(text):
    assert not {"special", "retrial"}.intersection(suggest(text, "", "pmix", None)["modules"])


@pytest.mark.parametrize(
    "text",
    [
        "환송 후 새로운 증거가 제시되었다",
        "상고심은 새로운 증거조사를 할 수 있다",
        "명백한 증거를 숨겼다",
    ],
)
def test_new_evidence_without_context(text):
    assert "retrial" not in suggest(text, "", "appeal", None)["modules"]


def test_no_assumed_opening_or_transition():
    assert step("opening", decision="pending").route == "opening_pending"
    assert step("opening", decision="grant", opening_final=False).route == "opening_pending"
    d = case("summary_order")
    d.pop("appeal")
    d["special"]["formal"]["state"] = "filed"
    assert run(d).holds == ("formal.acceptance_review",)


@pytest.mark.parametrize(
    "ground,expected", [("unfounded", "dismiss"), ("procedure", "quash_procedure")]
)
def test_extraordinary_no_personal_effect(ground, expected):
    s = step(
        "extraordinary",
        ground=ground,
        actor="prosecutor_general",
        inquiry="jurisdiction",
        final=True,
        written_supreme=True,
        within_request=True,
    )
    assert s.findings["candidate"] == expected and s.findings["affects_accused"] is False


@pytest.mark.parametrize("state", ["withdrawn", "rejected"])
def test_missing_finality_fact(state):
    s = step("formal", source="summary", actor="accused", state=state, all_resolved=True)
    assert s.route == "needs_facts" and s.findings["original_effect"] == "unresolved"


def test_immediate_prison_receipt():
    s = step(
        "formal",
        source="immediate",
        actor="accused",
        state="accepted",
        extension=False,
        to_chief=True,
        forwarded=True,
        period=dict(start="2026-11-02", warden="2026-11-09", end="2026-11-12"),
    )
    assert s.periods["period"]["chief_receipt"] == "2026-11-12"
    assert "453" not in s.references and s.route == "criteria_review"
