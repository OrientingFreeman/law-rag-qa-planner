import json
from datetime import date
from pathlib import Path

import pytest

from law_rag.reasoning import prosecution as p
from law_rag.reasoning.integrated_choices import suggest
from law_rag.reasoning.integrated_evidence import assess
from law_rag.reasoning.legal_schema import LegalReasoningSchema
from tools.review_integrated_evidence import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples/legal_reasoning"
NOW = p.CHECKED


def sample(name="prosecution"):
    return json.loads((EXAMPLES / (name + ".json")).read_text(encoding="utf-8"))


def check(stage, **overrides):
    facts = sample()["prosecution"][stage]
    facts.update(overrides)
    r = assess(as_of=NOW, prosecution={stage: facts})
    r.graph().validate()
    return r.screens[stage]


def one(stage, **facts):
    r = assess(as_of=NOW, prosecution={stage: facts})
    r.graph().validate()
    return r.screens[stage]


def test_integrated():
    case = sample()
    initial = json.dumps(case)
    r = assess(**case)
    assert json.dumps(case) == initial
    assert list(r.screens) == list(p.STAGES)
    assert r.holds == ("amendment.identity_review",)
    assert set(r.screens["amendment"].risks) == {"identity", "permission_conflict", "preparation"}
    assert r.screens["petition"].findings["limitation"] == "decision_date_for_limitation_only"
    assert r.screens["petition"].periods["filing"]["weekend_adjusted"] == "2026-11-16"
    assert len(r.to_dict()["reference_modules"]["66"]) == 4
    assert [n.node_id for n in r.graph().nodes].count("authority.66") == 1
    case["prosecution"]["amendment"].update(identity=True, preparation=True)
    assert not assess(**case).holds


@pytest.mark.parametrize(
    "role,ref",
    [
        ("representative", "225"),
        ("bereaved", "225"),
        ("relative", "226"),
        ("deceased_defamation", "227"),
        ("designated", "228"),
    ],
)
def test_holder(role, ref):
    r = check("complaint", holder=role, qualified=False)
    assert ref in r.references and "qualified" in r.risks


def test_complaint_prerequisites():
    for kind in ("none", "accusation"):
        r = one("complaint", offense="complaint_required", kind=kind)
        assert "complaint_absent" in r.risks
    assert "refiled" in check("complaint", refiled=True).risks
    assert "authorized" in check("complaint", proxy=True, authorized=False).risks
    assert "before_charge" in check("complaint", before_charge=False).risks
    assert check("complaint", joint=True, same_condition=False).route == "joint_review"
    assert "233" in check("complaint", joint=True, same_condition=True).references


def test_ordinary_withdrawal_form():
    r = one(
        "complaint", kind="accusation", offense="ordinary", withdrawn=True, withdrawal_form=False
    )
    assert r.risks == ("withdrawal_form",) and "239" in r.references
    assert "327" not in r.references


def test_opposition_separate_from_complaint():
    facts = dict(
        kind="complaint", holder="victim", offense="against_will", withdrawn=True, opposition=False
    )
    r = one("complaint", **facts)
    assert "233" not in r.references and p.PARTIES in r.references
    assert r.findings["joint_effect"] == "individual_review" and "condition" not in r.findings
    facts.update(opposition=True, before_judgment=True, effective_expression=True)
    assert one("complaint", **facts).route == "withdrawal_review"
    assert (
        check("complaint", withdrawn=True, before_judgment=False).findings["condition"]
        == "late_expression"
    )
    assert (
        check("complaint", withdrawn=True, before_judgment=True, effective_expression=True).route
        == "withdrawal_review"
    )


@pytest.mark.parametrize(
    "start,months,last",
    [
        ("2026-01-31", 1, "2026-02-28"),
        ("2024-01-30", 1, "2024-02-29"),
        ("2026-02-28", 3, "2026-05-31"),
        ("2026-08-31", 6, "2027-02-28"),
        ("2026-10-03", 3, "2027-01-03"),
    ],
)
def test_calendar(start, months, last):
    assert p._calendar_end(date.fromisoformat(start), months).isoformat() == last


@pytest.mark.parametrize(
    "end,holidays,expected",
    [
        ("2026-11-13", None, True),
        ("2026-11-16", None, True),
        ("2026-11-17", None, None),
        ("2026-11-17", [], False),
        ("2026-11-17", ["2026-11-16"], True),
        ("2026-11-18", ["2026-11-16"], False),
        (None, [], None),
    ],
)
def test_filing_clock(end, holidays, expected):
    r = one(
        "petition", path="rejected", filing=dict(start="2026-11-04", end=end, holidays=holidays)
    )
    assert r.periods["filing"]["within_period"] is expected
    assert ("filing" in r.risks) == (expected is False)


def test_prior_edition_kept_for_review():
    r = check("complaint", filing=dict(start="2026-05-02", end="2026-11-02"))
    assert r.route == "transition_review"


@pytest.mark.parametrize("eligible", [True, False, None])
def test_objection_standing(eligible):
    f = sample("nonreferral")
    f["prosecution"]["police"].update(decree_eligible=eligible, handled=True)
    r = assess(**f)
    s = r.screens["police"]
    assert s.findings["objector"] == "accuser" and p.OBJECT in s.references
    assert (
        s.route == {True: "criteria_review", False: "procedure_risk", None: "needs_facts"}[eligible]
    )
    assert not {"petition", "disposition"}.intersection(r.screens)


def test_extended_limit_based_on_dispatch():
    r = one(
        "police",
        decision="nonreferral",
        objected=True,
        extended=True,
        notice={"start": "2026-05-05", "end": "2026-05-08"},
        objection={"start": "2026-05-12", "end": "2026-11-06", "holidays": []},
    )
    assert r.route == "transition_review"
    assert r.periods["objection"]["nominal"] == "2026-08-12"
    assert r.periods["outer_limit"]["nominal"] == "2026-11-05"
    assert "outer_limit" in r.risks


def test_reinvestigation_distinct():
    r = one(
        "police", decision="nonreferral", objected=False, reinvestigation=True, request_time=False
    )
    assert "245-8" in r.references and "request_time" in r.risks
    assert "objection" not in r.periods


def test_appeal_late():
    r = check(
        "disposition",
        on_report=True,
        appeal={"start": "2026-10-22", "end": "2026-11-24", "holidays": []},
    )
    assert r.risks == ("appeal",)
    assert {"257", "258", "259", p.APPEAL}.issubset(r.references)


@pytest.mark.parametrize("crime", ["123", "124", "125", "126", "other"])
def test_petition_standing(crime):
    extra = dict(will_respected=False) if crime == "126" else {}
    facts = sample()["prosecution"]["petition"]
    del facts["entitled"]
    r = one("petition", applicant="accuser", crime=crime, **facts, **extra)
    if crime in {"123", "124", "125"}:
        assert r.route == "criteria_review"
    assert ("will_respected" in r.risks) == (crime == "126")
    assert (r.route == "special_standing_review") == (crime == "other")
    assert p.OBJECT not in r.references


def test_exception_paths():
    assert "appeal_missing" in one("petition", path="no_appeal").risks
    assert "renewed" in one("petition", path="reopened", renewed=False).risks
    assert "three_months" in one("petition", path="inactive", three_months=False).risks
    r = one("petition", path="expiry", imminent=True, filed_in_time=False)
    assert r.risks == ("filed_in_time",) and "filing" not in r.periods
    assert one("petition", result="pending").route == "pending_decision"
    assert "264" in one("petition", result="withdrawn", before_decision=True).references
    assert (
        "new_evidence"
        in one("petition", result="dismissed", charged_after_final=True, new_evidence=False).risks
    )


def test_indictment_and_refile():
    assert check("charge", prejudice=True, objected=True).route == "prejudice_review"
    assert (
        check("charge", prejudice=True, objected=False, advanced=True).route
        == "late_objection_review"
    )
    assert "duplicate" in check("charge", duplicate=True).risks
    assert (
        check("charge", withdrawn=True, withdrawal_valid=True, refiled=False).route
        == "withdrawal_review"
    )
    r = check("charge", withdrawn=True, withdrawal_valid=True, refiled=True, new_evidence=False)
    assert "new_evidence" in r.risks and {"327", "328", "329"}.issubset(r.references)


@pytest.mark.parametrize(
    "a,b,route",
    [
        (True, None, "criteria_review"),
        (None, True, "criteria_review"),
        (False, False, "procedure_risk"),
        (False, None, "needs_facts"),
    ],
)
def test_oral(a, b, route):
    r = one(
        "amendment",
        mode="oral",
        identity=True,
        present=True,
        beneficial=a,
        consented=b,
        permitted=True,
        notified=True,
        disadvantage=False,
    )
    assert r.route == route


def test_no_formal_change():
    r = one(
        "amendment", mode="unchanged", identity=True, within_charge=True, defense_preserved=False
    )
    assert r.risks == ("defense_preserved",) and p.DEFENSE in r.references


def test_separate_grounds():
    r = assess(
        as_of=NOW,
        investigation=dict(
            entrapment=dict(
                agency_link=True, prior_intent=False, opportunity_only=False, induced_by_scheme=True
            )
        ),
        prosecution={"charge": sample()["prosecution"]["charge"]},
    )
    assert "charge.inducement_review" in r.holds
    assert r.screens["exclusion"].route == "needs_facts"
    assert r.to_dict()["reference_modules"]["327"] == ["investigation", "charge"]


def test_gate():
    f = sample("integrated_evidence")
    f["prosecution"] = {"complaint": {"kind": "none", "offense": "complaint_required"}}
    r = assess(**f)
    assert r.screens["confession"].corroboration_route == "deferred"
    assert r.screens["exclusion"].route == "no_violation_reported"


@pytest.mark.parametrize("when", [None, "2026-10-01", "2026-12-25"])
def test_no_mixed_dates(when):
    r = assess(**dict(sample(), as_of=when))
    assert not r.screens and not r.graph().nodes and r.to_dict()["route"] == "date_review"


@pytest.mark.parametrize(
    "bad",
    [
        {},
        [],
        {"illegal": {}},
        {"charge": False},
        {"complaint": {"as_of": NOW}},
        {"police": {"answer": 1}},
        {"charge": {"prejudice": "false"}},
        {"charge": {"withdrawn": False, "refiled": False}},
        {"amendment": {"mode": "written", "present": True}},
        {"amendment": {"mode": "oral", "consented": 1}},
        {"complaint": {"kind": "accusation", "holder": "victim"}},
        {"complaint": {"kind": "none", "form": True}},
        {"complaint": {"kind": "none"}, "petition": {}},
        {"complaint": {"kind": "complaint"}, "police": {"on_report": 1}},
        {"complaint": {"kind": "accusation"}, "petition": {"applicant": "complainant"}},
        {"police": {"decision": "referred", "objected": False}},
        {"petition": {"path": "expiry", "filing": {}}},
        {"petition": {"applicant": "complainant", "crime": "123"}},
        {"petition": {"applicant": "accuser", "entitled": True}},
        {
            "disposition": {
                "decision": "nonprosecution",
                "on_report": True,
                "appealed": True,
                "notice": {"start": "2026-12-13"},
                "appeal": {"start": "2026-12-12"},
            }
        },
        {"petition": {"applicant": "accuser", "crime": "125", "will_respected": True}},
        {
            "petition": {"path": "inactive"},
            "disposition": {"decision": "nonprosecution", "appealed": False},
        },
        {"petition": {}, "disposition": {"decision": "indicted"}},
        {"petition": {"result": "dismissed"}, "charge": {}},
        {"disposition": {"decision": "nonprosecution"}, "amendment": {}},
        {"charge": {"withdrawn": True}, "amendment": {}},
        {
            "petition": {
                "result": "granted",
                "court_notice": {"start": "2026-12-03"},
                "court_decision": {"start": "2026-12-02"},
            }
        },
        {"petition": {"path": "rejected", "filing": {"start": "2026-12-12", "end": "2026-12-11"}}},
        {"petition": {"path": "rejected", "filing": {"start": "2026-12-12", "end": "2026-12-25"}}},
        {"petition": {"path": "rejected", "filing": {"start": "2026-12-12", "holidays": True}}},
        {"petition": {"path": "rejected", "filing": {"start": "20261212"}}},
        {
            "petition": {
                "path": "rejected",
                "filing": {"start": "2026-12-12", "deadline": "2026-12-20"},
            }
        },
    ],
)
def test_invalid(bad):
    with pytest.raises((ValueError, TypeError)):
        assess(as_of=NOW, prosecution=bad)


@pytest.mark.parametrize("name", ["prosecution", "nonreferral"])
def test_cli(name, monkeypatch, capsys):
    monkeypatch.setattr(
        "sys.argv", ["review", "assess", str(EXAMPLES / (name + ".json")), "--graph"]
    )
    main()
    graph = LegalReasoningSchema.from_dict(json.loads(capsys.readouterr().out))
    graph.validate()
    assert graph.metadata["admissibility"] is None and graph.metadata["review_required"]
    assert all(s["conditional"] for s in graph.metadata["stages"].values())


@pytest.mark.parametrize(
    "text",
    [
        "검사의 처분",
        "취소와 철회",
        "관할 고등법원",
        "특정 신청",
        "압수수색영장의 범죄사실과 기본적 사실관계가 동일한 경우",
        "피고인이 공소장부본을 송달받은 날부터 7일 이내에 국민참여재판을 신청한다",
    ],
)
def test_weak(text):
    assert not {"charge", "complaint", "petition", "change"}.intersection(
        suggest(text, "", "pmix", None)["order"]
    )


def test_multicue():
    d = suggest("친고죄의 고소 취소와 재정신청 대상 및 공소장변경 허가", "", "pmix", None)
    assert d["order"] == ["complaint", "petition", "change"] and d["date_review"]
    assert not suggest("고소기간", "", "complaint", NOW)["date_review"]
