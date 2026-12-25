import json
from copy import deepcopy
from pathlib import Path

import pytest

from law_rag.reasoning.integrated_choices import MODULES, suggest
from law_rag.reasoning.integrated_evidence import assess
from law_rag.reasoning.legal_schema import LegalReasoningSchema
from law_rag.reasoning.principles import Principles, STEPS, CHECKED

ROOT = Path(__file__).resolve().parents[1]
DATE = "2026-12-23"
CRIME = dict(fact="crime", strict=True, burden=True, standard=True)
INDIRECT = dict(kind="indirect", rational=True, consistent=True, alternatives=True)


def load(name):
    return json.loads(
        (ROOT / "examples/legal_reasoning" / (name + ".json")).read_text(encoding="utf-8")
    )


def review(**stages):
    result = assess(as_of=CHECKED, principles=stages)
    graph = result.graph()
    graph.validate()
    assert graph.metadata["review_required"] and graph.metadata["admissibility"] is None
    assert LegalReasoningSchema.from_dict(json.loads(graph.to_json())).to_json() == graph.to_json()
    return result


@pytest.mark.parametrize("name", STEPS)
def test_open_questions_are_not_negative_facts(name):
    r = review(**{name: {}})
    assert r.holds == (name + ".needs_facts",)
    assert r.to_dict()["follow_up"] and not r.screens[name].risks


@pytest.mark.parametrize("date", [None, "2026-10-01", "2026-12-26"])
def test_no_cross_edition_aggregation(date):
    r = assess(as_of=date, principles={"proof": CRIME, "weight": INDIRECT})
    assert not r.screens and not r.links and not r.graph().nodes
    assert r.holds == ("proof.date_review", "weight.date_review")


@pytest.mark.parametrize(
    "data",
    [
        {},
        [],
        {"verdict": True},
        {"weight": None},
        {"proof": {"strict": 1}},
        {"proof": {"fact": "crime", "verdict": "guilty"}},
        {"property": {"authority": "police", "action": "return", "notice": True}},
        {"publicity": {"mode": "judgment", "ground": True}},
        {"silence": {"role": "external", "silence": True}},
        {"surrender": {"recipient": "victim", "submission": True}},
    ],
)
def test_reject_bad_and_inapplicable_fields(data):
    with pytest.raises(ValueError):
        assess(as_of=DATE, principles=data)


@pytest.mark.parametrize("issue", ["due", "structure", "speed"])
def test_defense_even_when_other_issues_open(issue):
    r = review(fairness=dict(issue=issue, defense=False))
    assert r.screens["fairness"].risks == ("defense",)


def test_finality_and_restriction():
    assert review(presumption={"final": True}).holds == ("presumption.finality_review",)
    f = dict(final=False, no_prejudgment=True, restriction=True, basis=True)
    assert review(presumption=f).holds == ("presumption.needs_facts",)
    assert not review(presumption=dict(f, proportionate=True)).holds


@pytest.mark.parametrize(
    "fields,route",
    [
        (dict(mode="hearing", open=True), "criteria_review"),
        (dict(mode="hearing", open=False, ground=False, decision=True), "procedure_risk"),
        (dict(mode="judgment", open=False), "procedure_risk"),
        (dict(mode="victim", application=True, protection=True), "needs_facts"),
        (
            dict(mode="filming", permission=True, consent=False, public_interest=True),
            "criteria_review",
        ),
        (dict(mode="filming", permission=False, consent=True), "procedure_risk"),
        (dict(mode="juvenile", closed=True), "criteria_review"),
    ],
)
def test_publicity_branches(fields, route):
    assert review(publicity=fields).screens["publicity"].route == route


def test_witness_link_and_conflict():
    trial = {"witness": dict(mode="removal", necessity=True, restored=False, cross=True)}
    f = dict(mode="removal")
    result = assess(as_of=DATE, trial=trial, principles=dict(publicity=f))
    assert result.screens["publicity"].risks == ("restored",)
    assert f == {"mode": "removal"}
    with pytest.raises(ValueError, match="conflicting"):
        assess(as_of=DATE, trial=trial, principles=dict(publicity=dict(f, cross=False)))


def test_trial_and_investigation_warnings_are_separate():
    f = dict(role="accused", no_inference=True)
    r = assess(as_of=DATE, principles=dict(silence=f), trial=dict(hearing={"silence": False}))
    assert r.screens["silence"].risks == ("silence",)
    assert review(silence=dict(role="external", testimonial=False, incriminating=True)).holds == (
        "silence.scope_review",
    )
    data = load("silence_review")
    before = deepcopy(data)
    result = assess(**data)
    assert before == data
    assert result.screens["silence"].risks == ("silence",)
    assert result.to_dict()["stages"]["corroboration"]["route"] == "deferred"
    assert result.screens["weight"].route == "deferred"
    data["principles"]["silence"]["silence"] = True
    with pytest.raises(ValueError, match="conflicting"):
        assess(**data)


def test_surrender_does_not_establish_confession():
    r = review(surrender=dict(recipient="authority", voluntary=True, offense=True, submission=True))
    assert not r.holds and set(r.screens) == {"surrender"}
    assert "2003도3133" in r.screens["surrender"].references
    other = review(surrender=dict(recipient="victim", against_will=False, admission=True))
    assert other.screens["surrender"].risks == ("against_will",)
    assert "2003도3133" not in other.screens["surrender"].references


@pytest.mark.parametrize(
    "data,route",
    [
        (dict(action="discard", danger=True), "criteria_review"),
        (
            dict(action="discard", danger=False, prohibited=True, storage=True, consent=False),
            "procedure_risk",
        ),
        (dict(action="preserve", protected=True), "criteria_review"),
        (
            dict(
                action="sale",
                notice=True,
                confiscation=False,
                unreachable=True,
                storage=True,
                proceeds=True,
            ),
            "criteria_review",
        ),
        (
            dict(action="sale", notice=False, confiscation=True, storage=True, proceeds=True),
            "procedure_risk",
        ),
        (dict(action="return", notice=True, unnecessary=True), "criteria_review"),
        (dict(action="temporary", notice=True, evidence=True, ongoing=True), "needs_facts"),
        (
            dict(action="temporary", notice=True, evidence=True, ongoing=True, prompt=True),
            "criteria_review",
        ),
        (
            dict(action="temporary", notice=True, evidence=True, ongoing=False, request=True),
            "criteria_review",
        ),
        (dict(action="stolen", notice=True, clear=False), "procedure_risk"),
    ],
)
def test_court_property(data, route):
    assert review(property=dict(authority="court", **data)).screens["property"].route == route


def test_police_review_and_refusal():
    f = load("property_return")["principles"]["property"]
    r = review(property=f)
    assert r.holds == ("property.court_request_review",)
    assert {"94모51", "218-2"} <= set(r.screens["property"].references)
    assert review(property=dict(f, refused=False, consulted=False)).holds == (
        "property.procedure_risk",
    )
    assert not review(
        property=dict(
            authority="prosecutor", action="return", request=True, eligible=True, refused=False
        )
    ).holds


@pytest.mark.parametrize("fact", ["procedure", "confiscation", "sentencing"])
def test_no_automatic_free_proof(fact):
    assert review(proof=dict(fact=fact), weight=INDIRECT).holds == (
        "proof.proof_scope_review",
        "weight.deferred",
    )


@pytest.mark.parametrize("key", ["burden", "standard", "strict"])
def test_proof_before_weight(key):
    r = review(proof={**CRIME, key: False}, weight=INDIRECT)
    assert r.holds == ("proof.procedure_risk", "weight.deferred")
    assert r.screens["proof"].risks == (key,)


@pytest.mark.parametrize("key", ["consistent", "alternatives", "rational"])
def test_circumstantial_review(key):
    r = review(proof=CRIME, weight={**INDIRECT, key: False})
    assert r.holds == ("weight.procedure_risk",)
    assert "2010도14262" in r.screens["weight"].references


def test_defer_after_missing_support_but_never_before_it():
    data = load("circumstantial")
    r = assess(**data)
    assert not r.holds
    assert r.to_dict()["order"][-3:] == ["corroboration", "proof", "weight"]
    data["statement"]["support"] = []
    r = assess(**data)
    assert r.holds[-2:] == ("proof.deferred", "weight.deferred")
    data["as_of"] = CHECKED
    assert not assess(**data).screens


def test_impeachment_is_not_substantive_proof():
    use = load("impeachment")
    date = use.pop("as_of")
    r = assess(as_of=date, use=use, principles=dict(proof=CRIME, weight=INDIRECT))
    assert r.holds == ("proof.limited_use", "proof.deferred", "weight.deferred")


@pytest.mark.parametrize(
    "text,module,issue",
    [
        ("유죄판결이 확정되기 전 무죄로 추정한다", "principle", "presumption"),
        ("재판장의 법정 촬영 허가", "principle", "filming"),
        ("간접증거의 종합 평가", "proof", "indirect"),
        ("거증책임의 전환", "proof", "burden"),
        ("진술거부권의 고지", "silence", "warning"),
        ("자수 감경", "complaint", "surrender"),
        ("압수물의 대가 보관", "search", "disposal"),
        ("압수 장물의 환부", "search", "return"),
        ("가환부 청구", "search", "temporary"),
    ],
)
def test_local_hints(text, module, issue):
    r = suggest(text, "", "other", None)
    assert issue in r["modules"][module]["issues"] and r["date_review"]
    assert (
        set(MODULES[module][1].ISSUES[issue][0])
        <= Principles.statutes.keys() | Principles.precedents.keys()
    )


@pytest.mark.parametrize(
    "text",
    [
        "증거능력",
        "자백",
        "공개된 게시물",
        "보관 중인 서류",
        "증인 출석",
        "피의자 수사",
        "공소장 부본 송달",
        "증언거부권",
    ],
)
def test_weak_terms_do_not_import_heading(text):
    r = suggest(text, "간접증거와 진술거부권, 무죄추정 및 자수에 대하여", "other", None)
    assert not {"proof", "principle", "silence"}.intersection(r["order"])
    assert "surrender" not in r["modules"].get("complaint", {}).get("issues", [])


def test_police_warning_only_and_extra_constitutional_issue():
    text = "피의자에게 진술거부권을 고지한다"
    assert "silence" not in suggest(text, "", "other", DATE)["modules"]
    assert "silence" in suggest(text, "", "silence", DATE)["modules"]
    mixed = suggest(text + " 묵비에 따른 불이익", "", "other", DATE)
    assert {"interview", "silence"} <= mixed["modules"].keys()
