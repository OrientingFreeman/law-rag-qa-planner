import json
from pathlib import Path

import pytest

from law_rag.reasoning import judgment as j
from law_rag.reasoning.integrated_choices import _review_units, suggest, SegmentationReview
from law_rag.reasoning.integrated_evidence import assess
from law_rag.reasoning.legal_schema import LegalReasoningSchema
from tools.review_integrated_evidence import main

ROOT = Path(__file__).resolve().parents[1] / "examples/legal_reasoning"
NOW = "2026-12-24"


def example(name):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))


def review(**facts):
    r = assess(as_of=NOW, judgment=facts)
    r.graph().validate()
    assert r.to_dict()["admissibility"] is None
    return r


def base(**kw):
    return dict(
        dict(penalty="fine", ended="2021-12-25", joint=False, ordinary_law=True, stays=[]), **kw
    )


def limit(**kw):
    return review(limitation=base(**kw)).screens["limitation"]


def candidates(r):
    return r.screens["ruling"].findings["candidates"]


@pytest.mark.parametrize(
    "penalty,months,years",
    [
        ("death", None, 25),
        ("life", None, 15),
        ("custody", 120, 10),
        ("custody", 119, 7),
        ("custody", 60, 7),
        ("custody", 59, 5),
        ("disqualification", 120, 5),
        ("disqualification", 119, 3),
        ("disqualification", 60, 3),
        ("disqualification", 59, 1),
        ("fine", None, 5),
        ("minor_fine", None, 1),
        ("detention", None, 1),
        ("confiscation", None, 1),
    ],
)
def test_terms(penalty, months, years):
    extra = {"maximum_months": months} if months else {}
    if penalty == "death":
        extra["killing"] = False
    assert limit(penalty=penalty, **extra).periods["ordinary"]["years"] == years


def test_excluded_and_uncertain():
    excluded = limit(penalty="death", killing=True, aider=False)
    assert excluded.route == "exclusion_review" and not excluded.periods
    assert not limit(penalty="death", killing=True).periods
    assert limit(penalty="death", killing=True, aider=True).periods["ordinary"]["years"] == 25
    assert not limit(ordinary_law=False).periods
    assert limit(ordinary_law=None).route == "transition_review"
    assert not limit(stays=None).periods
    assert not limit(joint=True).periods
    assert not limit(penalty="custody").periods


@pytest.mark.parametrize(
    "end,expected,status",
    [
        ("2021-12-24", "2026-12-23", "expired"),
        ("2021-12-25", "2026-12-24", "last_day"),
        ("2021-12-26", "2026-12-25", "running"),
        ("2021-12-27", "2026-12-26", "running"),
        ("2020-02-29", "2025-02-28", "expired"),
        ("2021-01-01", "2025-12-31", "expired"),
    ],
)
def test_inclusive_no_holiday_extension(end, expected, status):
    s = limit(ended=end)
    assert s.periods["ordinary"]["last_day"] == expected
    assert s.periods["ordinary"]["status"] == status
    assert (s.route == "expiry_review") == (status == "expired")


def test_overlap_and_late_charge():
    case = example("limitation")
    r = assess(**case)
    assert case == example("limitation")
    clock = r.screens["limitation"].periods["ordinary"]
    assert (clock["start"], clock["suspended_days"], clock["last_day"]) == (
        "2021-12-05",
        12,
        "2026-12-16",
    )
    assert r.holds == ("limitation.expiry_review", "ruling.menso_review")
    assert candidates(r) == [dict(form="menso", article="326", number=3, ground="expiry")]
    facts = case["judgment"]["limitation"]
    facts["stays"].reverse()
    facts["charged"] = "2026-12-16"
    assert assess(**case).holds == ("limitation.boundary_review",)
    facts["charged"] = "2026-12-15"
    assert not candidates(assess(**case))


def test_no_revival_and_active():
    stay = dict(kind="abroad", start="2026-12-12", evasion=True)
    late = limit(ended="2021-12-12", stays=[stay]).periods["ordinary"]
    assert late["after_expiry"] == 1 and late["status"] == "expired"
    open_clock = limit(stays=[stay]).periods["ordinary"]
    assert open_clock["last_day"] is None and open_clock["status"] == "suspended"
    assert limit(stays=[dict(stay, evasion=False)]).periods["ordinary"]["suspended_days"] == 0
    assert not limit(stays=[dict(stay, evasion=None)]).periods


@pytest.mark.parametrize("relation", ["joint", "opposing", "employer", "unproven", "unknown"])
def test_accomplices(relation):
    stay = dict(kind="accomplice", relation=relation, start="2026-12-01", resume="2026-12-04")
    s = limit(joint=True, last_act="2022-01-01", stays=[stay])
    assert {j.OPPOSING, j.EMPLOYER, j.PROOF}.issubset(s.references)
    if relation == "unknown":
        assert not s.periods and s.route == "needs_facts"
    else:
        assert s.periods["ordinary"]["suspended_days"] == (3 if relation == "joint" else 0)


@pytest.mark.parametrize("kind", ["dismissal", "jurisdiction", "petition"])
def test_resumption(kind):
    s = limit(stays=[dict(kind=kind, start="2025-12-12", resume="2025-12-20")])
    assert s.periods["ordinary"]["suspended_days"] == 8


def test_trial_separate():
    stay = dict(kind="abroad", start="2026-12-01", resume="2026-12-05", evasion=True)
    s = limit(charged="2026-11-20", unresolved=True, trial_stays=[stay])
    assert s.periods["ordinary"]["suspended_days"] == 0
    assert s.periods["trial"]["last_day"] == "2051-11-23"
    s = limit(ended="2007-12-20", charged="2008-10-20", unresolved=True, trial_stays=[])
    assert s.route == "transition_review" and j.LEGACY in s.references
    assert "ordinary" not in s.periods and s.periods["trial"]["years"] == 15
    s = limit(ended="2007-12-21", charged="2008-10-20", unresolved=True, trial_stays=[])
    assert s.periods["trial"]["years"] == 25


def test_connect_petition_and_amendment():
    case = example("prosecution")
    facts = base(
        ended="2026-10-03",
        charged="2026-12-03",
        unresolved=True,
        trial_stays=[],
        revised_penalty=True,
    )
    case["judgment"] = {"limitation": facts}
    original = json.dumps(case)
    r = assess(**case)
    r.graph().validate()
    assert original == json.dumps(case)
    s = r.screens["limitation"]
    assert s.periods["ordinary"]["suspended_days"] == 16
    assert s.periods["trial"]["start"] == "2026-12-02"
    assert s.findings["actual_charge"] == "2026-12-03"
    assert r.to_dict()["reference_modules"]["262-4"] == ["petition", "limitation"]
    assert j.CHANGE in s.references and "amendment -> limitation" in r.links
    facts["charged"] = "2026-12-01"
    with pytest.raises(ValueError):
        assess(**case)


def test_disposition_date():
    case = example("prosecution")
    d = case["prosecution"]["disposition"]
    d = {k: d[k] for k in ("decision_time", "notice")}
    kw = dict(as_of=NOW, prosecution={"disposition": dict(d, on_report=True, decision="indicted")})
    r = assess(**kw, judgment={"limitation": base(unresolved=False)})
    assert r.screens["limitation"].findings["charge_for_clock"] == "2026-10-20"
    with pytest.raises(ValueError):
        assess(**kw, judgment={"limitation": base(charged="2026-10-22")})


def test_same_day_summary():
    case = example("prior_summary")
    r = assess(**case)
    assert r.holds == ("prior.scope_review",) and not candidates(r)
    assert r.to_dict()["follow_up"] and "457" in r.screens["prior"].references
    case["judgment"]["prior"]["before"] = False
    assert not candidates(assess(**case))
    case["judgment"]["prior"]["before"] = True
    assert candidates(assess(**case))[0]["ground"] == "prior_final"


@pytest.mark.parametrize("kind", ["conviction", "acquittal", "summary"])
@pytest.mark.parametrize("relation", ["same", "ideal", "distinct"])
def test_final(kind, relation):
    r = review(
        prior=(
            dict(kind=kind, relation=relation, same_person=True, final=True)
            if relation != "distinct"
            else dict(kind=kind, relation=relation, same_person=True)
        )
    )
    assert bool(candidates(r)) == (relation != "distinct")


@pytest.mark.parametrize("kind", ["procedural", "foreign", "notice", "discipline"])
def test_nonmerits(kind):
    r = review(prior=dict(kind=kind, same_person=True))
    assert not candidates(r) and "prior.special_effect_review" in r.holds


def test_habit_and_scope():
    facts = dict(
        kind="conviction",
        relation="habitual",
        same_person=True,
        final=True,
        cutoff="2026-10-10",
        other_act="2026-10-09",
    )
    assert candidates(review(prior=dict(facts, prior_habitual=True)))
    assert not candidates(review(prior=dict(facts, prior_habitual=False)))
    assert not candidates(review(prior=dict(facts, prior_habitual=True, other_act="2026-10-11")))
    assert not candidates(review(prior=dict(facts, prior_habitual=True, final=False)))
    assert not candidates(review(prior=dict(kind="conviction", same_person=False)))


@pytest.mark.parametrize("venue,article", [("same", "327"), ("barred", "328"), ("other", None)])
def test_pending(venue, article):
    r = review(prior=dict(kind="pending", same_person=True, relation="same", venue=venue))
    assert [c["article"] for c in candidates(r)] == ([article] if article else [])


@pytest.mark.parametrize(
    "article,grounds",
    [
        ("326", "prior_final general_amnesty expiry penalty_abolished"),
        (
            "327",
            "no_jurisdiction grave_illegality abuse duplicate unlawful_refiling complaint_withdrawn opposition invalid_prosecution",
        ),
        ("328", "charge_withdrawn death_or_dissolution competing_courts no_alleged_offense"),
    ],
)
def test_all_grounds(article, grounds):
    for i, ground in enumerate(grounds.split(), 1):
        r = review(ruling=dict(grounds=[ground]))
        assert candidates(r) == [
            dict(form=j.FORMS[article], article=article, ground=ground, number=i)
        ]


def test_competing_and_deferred():
    case = example("integrated_evidence")
    case["judgment"] = {"ruling": {"grounds": ["expiry", "abuse", "death_or_dissolution"]}}
    r = assess(**case)
    assert "ruling.competing_forms_review" in r.holds
    assert len(candidates(r)) == 3 and r.screens["confession"].corroboration_route == "deferred"


@pytest.mark.parametrize(
    "stage,data,reason",
    [
        ("complaint", {"offense": "complaint_required", "kind": "none"}, "invalid_prosecution"),
        (
            "complaint",
            {
                "offense": "against_will",
                "opposition": True,
                "before_judgment": True,
                "effective_expression": True,
            },
            "opposition",
        ),
        ("charge", {"withdrawn": True, "refiled": False}, "charge_withdrawn"),
        (
            "charge",
            {"withdrawn": True, "refiled": True, "new_evidence": False},
            "unlawful_refiling",
        ),
        ("charge", {"duplicate": True}, "duplicate"),
    ],
)
def test_previous_checks(stage, data, reason):
    r = assess(as_of=NOW, prosecution={stage: data}, judgment={"ruling": {}})
    assert [c["ground"] for c in candidates(r)] == [reason]


@pytest.mark.parametrize("as_of", [None, "2026-10-01", "2026-12-25"])
def test_unsupported(as_of):
    r = assess(as_of=as_of, judgment={"prior": {}, "ruling": {"grounds": ["duplicate"]}})
    assert r.to_dict()["route"] == "date_review" and not r.graph().nodes


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"extra": {}},
        {"prior": []},
        {"ruling": {"grounds": "expiry"}},
        {"ruling": {"grounds": ["unknown"]}},
        {"limitation": base(), "ruling": {"grounds": ["expiry"]}},
        {
            "prior": {"kind": "conviction", "same_person": False},
            "ruling": {"grounds": ["prior_final"]},
        },
        {"limitation": base(ended="2026-12-25")},
        {"limitation": base(ended="20261130")},
        {"limitation": base(penalty="custody", maximum_months=True)},
        {"limitation": base(joint=True, last_act="2021-12-09")},
        {"limitation": base(charged="2020-12-25")},
        {"limitation": base(stays=[{"kind": "abroad", "start": "2026-12-10", "evasion": 1}])},
        {"limitation": base(stays=[{"kind": "dismissal", "start": "2026-12-10"}])},
        {
            "limitation": base(
                stays=[{"kind": "petition", "start": "2026-12-10", "resume": "2026-12-03"}]
            )
        },
        {
            "limitation": base(
                stays=[{"kind": "accomplice", "relation": "joint", "start": "2026-12-01"}]
            )
        },
        {
            "limitation": base(
                charged="2025-12-01",
                unresolved=True,
                trial_stays=[{"kind": "petition", "start": "2026-10-10"}],
            )
        },
        {"limitation": base(stays=[{"kind": "other", "start": "2026-10-10"}])},
        {"limitation": base(typo=True)},
    ],
)
def test_reject_invalid(bad):
    with pytest.raises(ValueError):
        review(**bad)


def test_count():
    q = dict(
        question_id="q",
        stem="모두 몇 개인가?",
        passage="○ 공소시효 완성\n○ 피고인 사망",
        units=[dict(body="1개", id="q:1"), dict(body="2개", id="q:2")],
    )
    assert _review_units(q) == [
        ("q:derived:count-1", "공소시효 완성", "passage"),
        ("q:derived:count-2", "피고인 사망", "passage"),
    ]
    with pytest.raises(SegmentationReview):
        _review_units(dict(q, passage="○ 처음\n이어서"))
    assert not suggest("단순한 판결의 선고", "기판력", "final", NOW)["order"]


@pytest.mark.parametrize("name", ["limitation", "prior_summary"])
def test_cli(name, capsys):
    main_args = ["assess", str(ROOT / (name + ".json")), "--graph"]
    import sys
    from unittest.mock import patch

    with patch.object(sys, "argv", ["review", *main_args]):
        main()
    graph = LegalReasoningSchema.from_dict(json.loads(capsys.readouterr().out))
    graph.validate()
    assert graph.metadata["review_required"] and graph.metadata["admissibility"] is None
