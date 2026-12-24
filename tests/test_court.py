import json
from pathlib import Path

import pytest

from law_rag.reasoning.integrated_choices import suggest
from law_rag.reasoning.integrated_evidence import assess
from law_rag.reasoning.legal_schema import LegalReasoningSchema
from law_rag.reasoning.court import GROUNDS, STAGES, Court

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
        if isinstance(stage, Court):
            assert set(stage.references) <= stage.statutes.keys() | stage.precedents.keys()
    return review


def step(name, **facts):
    return run(dict(as_of=DATE, court={name: facts})).screens[name]


def example(name, key, **kw):
    return step(key, **dict(case(name)["court"][key], **kw))


@pytest.mark.parametrize("name", STAGES)
def test_empty_stage(name):
    assert step(name).route == "needs_facts"


@pytest.mark.parametrize("date", [None, "2026-10-01", "2026-12-25"])
def test_window(date):
    r = run(dict(case("identity"), as_of=date))
    assert not r.screens and r.holds == ("accused.date_review",)


@pytest.mark.parametrize(
    "court",
    [
        {},
        None,
        [],
        {"typo": {}},
        {"recusal": []},
        {"disqualification": {"grounds": ["typo"]}},
        {"joinder": {"first": 1}},
        {"allocation": {"action": "outside", "necessary": 1}},
        {"recusal": {"proof": {"start": "2026-12-25"}}},
        {"jurisdiction": {"power": "none", "bench": "panel"}},
    ],
)
def test_reject_extra_and_invalid(court):
    with pytest.raises(ValueError):
        assess(as_of=DATE, court=court)


def test_power_is_not_venue():
    r = run(dict(as_of=DATE, court={"jurisdiction": {"power": "none"}}))
    assert r.screens["ruling"].findings["candidates"][0]["number"] == 1
    m = run(dict(as_of=DATE, court={"jurisdiction": {"power": "military"}}))
    assert "ruling" not in m.screens and "16-2" in m.screens["jurisdiction"].references
    with pytest.raises(ValueError):
        assess(
            as_of=DATE,
            court={"jurisdiction": {"power": "military"}},
            judgment={"ruling": {"grounds": ["no_jurisdiction"]}},
        )


@pytest.mark.parametrize("objection", ["before", "after", "absent"])
def test_territory(objection):
    s = step(
        "jurisdiction",
        power="ordinary",
        bench="single",
        basis="ordinary",
        venue="none",
        objection=objection,
    )
    assert (s.route == "territorial_review") == (objection == "before")
    assert "ruling" not in s.findings


@pytest.mark.parametrize("excepted,expected", [(None, None), (True, "single"), (False, "panel")])
def test_bench(excepted, expected):
    s = step(
        "jurisdiction",
        power="ordinary",
        bench="single",
        basis="serious",
        excepted=excepted,
        venue="present",
        at_charge=True,
        forced=True,
        lawful=False,
    )
    assert s.findings["expected_bench"] == expected
    assert "lawful" in s.risks and "2011도12927" in s.references
    assert (s.route == "subject_matter_review") == (excepted is False)


@pytest.mark.parametrize(
    "first,designated,blocked",
    [
        (True, False, False),
        (False, True, False),
        (True, True, True),
        (False, False, True),
        (None, True, False),
        (False, None, False),
    ],
)
def test_priority(first, designated, blocked):
    s = example("court_priority", "joinder", first=first, later_designated=designated)
    assert ("ruling" in s.findings) == blocked
    if None in (first, designated):
        assert s.route == "needs_facts"


def test_ruling_appeal():
    r = run(case("court_priority"))
    assert "joinder -> ruling.competing_courts" in r.links
    assert r.screens["ruling"].findings["candidates"][0]["article"] == "328"
    assert r.screens["appeal_challenge"].findings["default_stay"] == "statutory"
    r = run(dict(as_of=DATE, court={"joinder": {"relation": "identical", "courts": "same"}}))
    assert r.screens["ruling"].findings["candidates"][0]["article"] == "327"
    assert (
        step("joinder", relation="identical", courts="different_level", bench="single").findings[
            "ruling"
        ]
        == "competing_courts"
    )
    with pytest.raises(ValueError):
        assess(**case("court_priority"), judgment={"ruling": {"grounds": ["duplicate"]}})


@pytest.mark.parametrize(
    "fields,route",
    [
        (
            dict(courts="different_level", level="first", separately_pending=False),
            "panel_jurisdiction",
        ),
        (dict(courts="different_level", level="first", separately_pending=True), "panel_decision"),
        (
            dict(
                courts="different_place",
                separately_pending=True,
                application=True,
                common_superior=True,
            ),
            "superior_decision",
        ),
        (dict(courts="different_place", separately_pending=False), "related_venue"),
    ],
)
def test_related(fields, route):
    s = step("joinder", relation="accessory", **fields)
    assert s.findings["related_number"] == 4 and s.findings["route"] == route


def test_allocation():
    assert "authority" in step("allocation", action="designation", actor="accused").risks
    assert "authority" not in step("allocation", action="relocation", actor="accused").risks
    assert (
        step(
            "allocation",
            action="amendment",
            direction="to_panel",
            level="appeal",
            transferred=False,
        ).findings["destination"]
        == "high_court"
    )
    assert (
        step("allocation", action="amendment", direction="to_single", level="first").route
        == "retention_review"
    )
    assert step("allocation", action="treatment").route == "treatment_review"
    with pytest.raises(ValueError):
        assess(
            as_of=DATE,
            court={"allocation": {"action": "amendment"}},
            prosecution={"amendment": {"mode": "unchanged"}},
        )


@pytest.mark.parametrize("ground,number", GROUNDS.items())
def test_grounds(ground, number):
    s = step("disqualification", role="judge", grounds=[ground], participated=True)
    assert s.findings["numbers"] == [number] and s.findings["appeal_ground"] == "361-5.7"


@pytest.mark.parametrize(
    "ground", ["warrant", "summary_first", "preservation", "de_facto_spouse", "election_request"]
)
def test_limits(ground):
    assert step("disqualification", role="judge", grounds=[ground]).findings["excluded"] is False


def test_non_judges_and_appeal():
    assert not step("disqualification", role="clerk", grounds=["prior"]).findings["excluded"]
    s = step("disqualification", role="interpreter", grounds=["witness", "prior"])
    assert s.findings["numbers"] == [4] and "2010도13583" in s.references
    d = dict(role="judge", grounds=["summary_appeal"], participated=True)
    r = run(
        dict(as_of=DATE, court={"disqualification": d}, appeal={"kind": "appeal", "filing": {}})
    )
    assert r.screens["appeal_filing"].findings["ground_candidate"] == "361-5.7"


def motion(**changes):
    facts = dict(
        role="judge",
        seat="member",
        target="court",
        actor="accused",
        cause="bias",
        objective=True,
        delay=False,
        written=True,
        proof={"start": "2026-12-10", "end": "2026-12-14"},
        state="pending",
    )
    facts.update(changes)
    return step("recusal", **facts)


@pytest.mark.parametrize(
    "action,pause", [("regular", True), ("urgent", False), ("pronouncement", False)]
)
def test_pause(action, pause):
    s = motion(action=action, panel_available=False, opinion=True)
    assert s.periods["proof"]["weekend_adjusted"] == "2026-12-14"
    assert s.findings["pause"] is pause and s.findings["decider"] == "immediate_superior"


def test_summary_and_ordinary_remedies():
    d = case("judge_recusal")
    r = run(d)
    assert d == case("judge_recusal")
    assert r.screens["appeal_challenge"].findings["default_stay"] == "no_automatic_stay"
    assert "23" in r.screens["appeal_challenge"].references
    assert r.screens["recusal"].risks == ("objective", "proof")
    d["court"]["recusal"].update(
        state="rejected",
        panel_available=True,
        opinion=True,
        proof={"start": "2026-12-07", "end": "2026-12-10"},
    )
    r = run(d)
    assert r.screens["appeal_challenge"].findings["default_stay"] == "statutory"
    assert r.screens["recusal"].findings["summary_ground"] is False


def test_screening():
    assert motion(delay=True).findings["pause"] is False
    assert motion(target="judge").findings["decider"] == "recipient"
    assert motion(state="admitted", opinion=True).findings["deemed_granted"]
    assert (
        motion(proof={"start": "2026-12-07", "end": "2026-12-11"}).findings["summary_ground"]
        is None
    )
    assert motion(proof={"start": "2026-10-01", "end": "2026-10-02"}).route == "transition_review"
    assert "consistent" in motion(actor="defense", consistent=False).risks
    s = step("recusal", role="specialist", state="pending")
    assert "279-5" in s.references and "22" not in s.references
    assert step("recusal", role="interpreter", delay=True).findings["decider"] == "affiliated_judge"
    assert step("avoidance", recognized=True, written=False, panel_available=True).risks == (
        "written",
    )


def test_identity():
    r = run(case("identity"))
    assert "ruling" not in r.screens
    s = r.screens["accused"]
    assert s.findings["charged"] == "impersonator" and "97도2215" in s.references
    assert s.risks == ("served",)


@pytest.mark.parametrize(
    "person,actor,ok",
    [
        ("suspect", "interested", True),
        ("suspect", "court", False),
        ("accused", "interested", False),
        ("accused", "court", True),
        ("accused", "prosecutor", True),
    ],
)
def test_agent(person, actor, ok):
    s = step(
        "representation",
        kind="corporation",
        available=False,
        person=person,
        actor=actor,
        appointed=True,
    )
    assert ("authority" not in s.risks) == ok


def test_assistance_private_and_prosecution():
    assert step(
        "representation",
        kind="assistant",
        actor="trusted",
        unavailable=False,
        reported=True,
        consistent=True,
    ).risks == ("unavailable",)
    assert step(
        "counsel",
        actor="sibling",
        lawyer=False,
        permission=True,
        lower=False,
        stage="precharge",
        first=False,
        document=True,
    ).risks == ("lower", "first")
    assert step("prosecutor", issue="minister", scope="individual", chief_only=False).risks == (
        "chief_only",
    )
    assert (
        step("prosecutor", issue="objection", grounds=True, protected=True).route
        == "criteria_review"
    )
    assert step("prosecutor", issue="legacy").route == "historical_law_review"


def test_codefendant():
    d = case("codefendant")
    r = run(d)
    assert "witness.warned -> codefendant.warned" in r.links
    assert r.screens["codefendant"].risks == ("warned",)
    assert "2024도163" in r.screens["codefendant"].references
    assert (
        "separated"
        in step("codefendant", issue="witness", relation="accomplice", separation="none").risks
    )
    assert "392" in step("codefendant", issue="appeal", level="final").references
    assert "2014도13797" in step("codefendant", issue="defense", conflict_free=False).references
    d["court"]["codefendant"]["warned"] = True
    with pytest.raises(ValueError):
        assess(**d)


@pytest.mark.parametrize(
    "text,module,issue",
    [
        ("기피신청의 지연 목적", "judge", "stay"),
        ("법관의 회피신청", "judge", "avoidance"),
        ("군사법원의 재판권", "court", "power"),
        ("동일사건의 사물관할", "court", "priority"),
        ("피모용자의 정식재판", "accused", "service"),
        ("특별대리인", "actor", "representation"),
        ("공동피고인의 증인적격", "codef", "witness"),
    ],
)
def test_candidate(text, module, issue):
    d = suggest(text, "", "pmix", None)
    assert issue in d["modules"][module]["issues"] and d["date_review"]


def test_weak_cues():
    assert not {"judge", "actor", "court", "codef", "accused"}.intersection(
        suggest("검사와 피고인, 법원, 제척기간, 증인", "", "pmix", DATE)["modules"]
    )


def test_avoidance_and_independent_witness():
    s = step("avoidance", role="clerk", recognized=True, written=True, panel_available=True)
    assert "25" in s.references and s.findings["mandatory"]
    s = step(
        "codefendant",
        issue="witness",
        relation="independent",
        distinct=True,
        oath=False,
        incrimination=False,
    )
    assert "2005도7601" in s.references and s.risks == ("oath",)


def test_integrated_recusal_conflicts():
    d = case("judge_recusal")
    del d["appeal"]["challenge"]["express"]
    assert run(d).screens["appeal_challenge"].route == "criteria_review"
    with pytest.raises(ValueError):
        assess(**d, special={"opening": {}})
    d["court"]["recusal"]["role"] = "clerk"
    with pytest.raises(ValueError):
        assess(**d)


def test_presiding_judge_order():
    d = case("judge_recusal")
    d["court"]["recusal"].update(issuer="assigned", seat="assigned")
    with pytest.raises(ValueError):
        assess(**d)
    d["appeal"] = {
        "kind": "judge",
        "challenge": {
            "affiliated": True,
            "extension": False,
            "period": {"start": "2026-12-14", "end": "2026-12-21"},
        },
    }
    r = run(d)
    challenge = r.screens["appeal_challenge"]
    assert challenge.findings["subject"] == "recusal"
    assert challenge.findings["default_stay"] == "by_order"
    assert "416" in challenge.references and "405" not in challenge.references
    del d["court"]["recusal"]["issuer"]
    with pytest.raises(ValueError):
        assess(**d)
