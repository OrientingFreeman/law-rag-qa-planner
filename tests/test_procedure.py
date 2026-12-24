import json
from pathlib import Path

import pytest

from law_rag.reasoning.integrated_choices import _review_units, suggest
from law_rag.reasoning.evidence_choices import SegmentationReview
from law_rag.reasoning.integrated_evidence import assess
from law_rag.reasoning.legal_schema import LegalReasoningSchema
from law_rag.reasoning.procedure import STAGES, Process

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
        if isinstance(stage, Process):
            assert set(stage.references) <= stage.statutes.keys() | stage.precedents.keys()
    return review


def step(name, **facts):
    return run(dict(as_of=DATE, procedure={name: facts})).screens[name]


def example(name, key, **kw):
    return step(key, **dict(case(name)["procedure"][key], **kw))


@pytest.mark.parametrize("name", STAGES)
def test_empty(name):
    assert step(name).route == "needs_facts"


@pytest.mark.parametrize("when", [None, "2026-10-01", "2026-12-25"])
def test_date_guard(when):
    r = run(dict(case("procedural_defect"), as_of=when))
    assert not r.screens and "act.date_review" in r.holds


@pytest.mark.parametrize(
    "data",
    [
        {},
        [],
        {"act": None},
        {"typo": {}},
        {"act": {"kind": "bad"}},
        {"act": {"kind": "mistake", "material": 1}},
        {"duration": {"count": True}},
        {"duration": {"count": 0}},
        {"service": {"method": "postal", "ordered": True}},
        {"minutes": {"issue": "proof", "granted": True}},
        {"costs": {}, "compensation": {}},
        {"compensation": {"final": True, "exceptions": ["unknown"]}},
        {"access": {"kind": "pending", "purpose": True}},
    ],
)
def test_invalid(data):
    with pytest.raises(ValueError):
        assess(as_of=DATE, procedure=data)


def test_formation_and_cure():
    assert step("act", kind="indictment", filed=False).route == "formation_review"
    assert (
        step("act", kind="indictment", filed=True, signed=False, supplemented=True).route
        == "supplement_review"
    )
    assert (
        step("act", kind="indictment", filed=True, signed=False, supplemented=False).route
        == "form_defect_review"
    )
    assert step("act", kind="mistake", material=True, without_fault=False).risks == (
        "without_fault",
    )
    assert step("act", kind="counsel", in_name=True, timely_appointment=False).risks == (
        "timely_appointment",
    )
    assert step("act", kind="recusal", pause=True, stopped=False).risks == ("stopped",)
    assert step("act", kind="prejudice", objected=False, advanced=True).route == "objection_review"


@pytest.mark.parametrize("key", ["time", "informed", "declined", "waived"])
def test_jury(key):
    d = dict(kind="jury", asked=False, time=True, informed=True, declined=True, waived=True)
    assert step("act", **d).route == "cure_candidate"
    d[key] = False
    assert step("act", **d).route == "jury_defect_review"


def test_proxies():
    assert step("act", kind="proxy", task="testimony").risks == ("delegable",)
    assert "236" in step("act", kind="proxy", task="complaint", authorized=True).references


def test_hearing_and_witness():
    r = run(
        dict(
            as_of=DATE,
            procedure={"act": {"kind": "witness", "consent": True}},
            trial={"witness": {"notice": False}},
        )
    )
    assert (
        "witness.notice -> act.notice" in r.links
        and r.screens["act"].route == "participation_review"
    )
    with pytest.raises(ValueError):
        assess(
            as_of=DATE,
            procedure={"act": {"kind": "copy", "served": True}},
            prosecution={"charge": {"served": False}},
        )


@pytest.mark.parametrize(
    "kind,key,ref",
    [
        ("private", "signature", "59"),
        ("official", "edits", "58"),
        ("examination", "entries", "48"),
        ("copy", "source", "46"),
    ],
)
def test_documents(kind, key, ref):
    s = step("documents", kind=kind, **{key: False})
    assert key in s.risks and ref in s.references


def test_records():
    assert step("documents", kind="publication", before=True, justified=False).risks == (
        "justified",
    )
    assert step("access", kind="pending", actor="delegate", mandate=False).risks == ("mandate",)
    assert (
        step("access", kind="final_file", restricted=True).findings["review_forum"]
        == "corresponding_court"
    )
    assert (
        step("access", kind="final_judgment", restricted=True).findings["review_forum"]
        == "holding_court"
    )
    assert "54" in step("minutes", issue="preparation", objection=True, attached=False).references
    assert "56-2" in step("minutes", issue="recording").references
    assert step("minutes", issue="proof", procedural=False).risks == ("procedural",)
    r = run(case("procedural_defect"))
    assert r.screens["minutes"].findings["bar"] == "conviction_use"


def test_service_clock():
    d = case("summary_service")
    r = run(d)
    assert d == case("summary_service")
    assert r.screens["service"].findings["nominal_last_day"] == "2026-11-16"
    assert r.screens["formal"].periods["period"]["start"] == "2026-11-17"
    assert r.screens["formal"].periods["period"]["within_period"]
    d["special"]["formal"]["period"]["start"] = "2026-11-02"
    with pytest.raises(ValueError):
        assess(**d)


@pytest.mark.parametrize("key", ["searched", "ordered", "posted"])
def test_incomplete_public_service(key):
    s = example("summary_service", "service", **{key: False})
    assert key in s.risks and "verified_date" not in s.findings


def test_repeat_service():
    s = example("summary_service", "service", first=False, effective="2026-11-10")
    assert s.findings["wait_days"] == 5
    with pytest.raises(ValueError):
        example("summary_service", "service", first=False, effective="2026-11-07")
    with pytest.raises(ValueError):
        example("summary_service", "service", effective="2026-11-16")
    assert step(
        "service", document="summons", method="public", ground="beyond", no_other=False
    ).risks == ("no_other",)


def test_postal_notice():
    s = step("service", method="postal", document="other", unreported=True, arrived=False)
    assert s.risks == ("arrived",) and "verified_date" not in s.findings
    assert step("service", method="agent", free=False).risks == ("free",)
    assert step("service", method="prosecutor", office=False).risks == ("office",)
    assert step("service", method="special").route == "special_service_review"


def test_brief_and_recovery():
    d = dict(
        as_of=DATE,
        procedure={
            "service": {
                "document": "record_notice",
                "method": "personal",
                "recipient": True,
                "effective": "2026-11-03",
            }
        },
        appeal={"kind": "appeal", "brief": {"reasons": {"end": "2026-11-23"}}},
    )
    r = run(d)
    assert r.screens["appeal_brief"].periods["reasons"]["within_period"]
    r = run(
        dict(
            as_of=DATE,
            procedure=case("summary_service")["procedure"],
            appeal={"kind": "formal", "recovery": {}},
        )
    )
    assert "service -> appeal_recovery.public_notice" in r.links


def duration(kind="ordinary", unit="days", count=3, **dates):
    flags = {"extension": False} if kind == "ordinary" else {}
    return step("duration", kind=kind, unit=unit, count=count, period=dates, **flags)


@pytest.mark.parametrize(
    "kind,nominal,ok",
    [
        ("ordinary", "2026-12-13", True),
        ("custody", "2026-12-12", False),
        ("limitation", "2026-12-12", False),
    ],
)
def test_day_count(kind, nominal, ok):
    s = duration(kind, start="2026-12-10", end="2026-12-14")
    assert s.periods["period"]["nominal"] == nominal and s.periods["period"]["within_period"] is ok


def test_months_years_and_holidays():
    assert (
        duration(unit="months", count=1, start="2026-10-31").periods["period"]["nominal"]
        == "2026-11-30"
    )
    assert (
        duration("custody", "months", 2, start="2026-10-02").periods["period"]["nominal"]
        == "2026-12-01"
    )
    assert (
        duration("limitation", "years", 1, start="2026-12-01").periods["period"]["nominal"]
        == "2027-11-30"
    )
    assert duration(start="2026-12-10", end="2026-12-15").periods["period"]["within_period"] is None
    assert duration(start="2026-12-10", end="2026-12-15", holidays=["2026-12-14"]).periods[
        "period"
    ]["within_period"]
    assert duration(start="2026-09-30", end="2026-10-02").route == "transition_review"


@pytest.mark.parametrize("end,ok", [("2026-12-04T10:00:00", True), ("2026-12-04T10:00:01", False)])
def test_hours(end, ok):
    s = duration(unit="hours", count=48, start="2026-12-02T10:00:00", end=end)
    assert s.periods["period"]["within_period"] is ok


@pytest.mark.parametrize(
    "start",
    ["2026-12-01", "2026-12-01T12:00:00+09:00", "2026-12-25T00:00:00", "2026-12-01 09:00:00"],
)
def test_bad_time(start):
    with pytest.raises(ValueError):
        duration(unit="hours", start=start)


def test_link_detention():
    d = case("warrant_clock")
    r = run(d)
    assert d == case("warrant_clock")
    assert r.screens["duration"].findings["excluded_seconds"] == 26 * 3600
    assert r.screens["detention"].timing["counted_seconds"] == 48 * 3600
    d["detention"]["elapsed_seconds"] = 0
    with pytest.raises(ValueError):
        assess(**d)


def test_warrant_missing_vs_zero():
    assert not example("warrant_clock", "duration", review=None).periods
    assert "period" in example("warrant_clock", "duration", review=False).risks
    with pytest.raises(ValueError):
        example("warrant_clock", "duration", count=49)
    with pytest.raises(ValueError):
        example(
            "warrant_clock",
            "duration",
            review={"received": "2026-12-15T11:00:00", "returned": "2026-12-15T12:00:00"},
        )


def test_appeal_trigger():
    r = run(case("decision_reasons"))
    assert r.screens["appeal_filing"].periods["period"]["start"] == "2026-12-10"
    assert r.screens["appeal_filing"].risks == ("period",)
    assert r.screens["adjudication"].risks == ("answered",)
    assert r.screens["adjudication"].periods["schedule"]["within_period"]
    with pytest.raises(ValueError):
        example("decision_reasons", "adjudication", pronounced="2026-12-11")


@pytest.mark.parametrize("form", ["decision", "order"])
def test_no_reasons(form):
    s = step("adjudication", form=form, written=False, recorded=True, appealable=False, notice=True)
    assert s.route == "criteria_review"
    assert step("adjudication", form=form, appealable=True, reasons=False).risks == ("reasons",)


def test_correction():
    assert step("correction", kind="clerical", obvious=True, unchanged=False).risks == (
        "unchanged",
    )
    s = step(
        "correction",
        kind="cassation",
        actor="appellant",
        written=True,
        request={"start": "2026-12-01", "end": "2026-12-11"},
    )
    assert s.periods["request"]["within_period"] and s.findings["form"] == "judgment"
    assert "request" not in step("correction", kind="cassation", actor="court").periods


def test_accused_costs():
    s = step("costs", party="accused", outcome="sentence", unable=True, imposed=False)
    assert s.findings["burden"] == "hardship_exception"
    s = step(
        "costs",
        party="accused",
        outcome="prosecution_only",
        imposed=True,
        termination="judicial",
        merits=False,
        amount=False,
    )
    assert s.risks == ("prosecution_only", "merits")
    assert s.findings["calculator"] == "executing_prosecutor"
    assert s.findings["remedy"] == "with_merits"


def test_third_party_costs():
    s = step("costs", party="complainant", initiated=True, result=True, fault=False, imposed=False)
    assert "burden" not in s.findings and s.risks == ("fault",)
    s = step(
        "costs", party="applicant", failed=True, imposed=True, termination="other", last_court=False
    )
    assert s.findings["remedy"] == "immediate" and "last_court" in s.risks
    s = step("costs", party="withdrawer", withdrawn=True, imposed=True, termination="judicial")
    assert "192" in s.references


def test_reimbursement():
    d = case("cost_compensation")
    r = run(d)
    assert r.screens["compensation"].route == "reduction_review"
    assert r.screens["compensation"].periods["knowledge"]["nominal"] == "2029-10-19"
    assert r.screens["compensation"].periods["finality"]["nominal"] == "2031-10-15"
    assert "compensation -> appeal_challenge.express" in r.links
    assert step("compensation", final=False).risks == ("final",)
    with pytest.raises(ValueError):
        example("cost_compensation", "compensation", known_date="2026-10-14")
    with pytest.raises(ValueError):
        assess(as_of=DATE, procedure=d["procedure"], appeal={"kind": "appeal", "filing": {}})


def numeric():
    return dict(
        question_id="q",
        stem="괄호 안에 들어갈 숫자를 모두 합한 것은?",
        units=[dict(id="q:" + str(i), body=str(i), kind="option") for i in (1, 2, 3, 4)],
        passage="ㄱ. 선고 후 ( )일\nㄴ. 구속 후 ( )시간",
    )


def test_sum_segments():
    d = numeric()
    u = _review_units(d)
    assert [x[0] for x in u] == ["q:derived:sum-1", "q:derived:sum-2"]
    assert (
        _review_units(dict(d, extra="[[상자:보 기]]\n" + d["passage"] + "\n[[/상자]]", passage=""))
        == u
    )
    assert len(_review_units(dict(d, passage="○ ( )일\n○ ( )년"))) == 2
    for bad in ("", "ㄱ. ( )일\nㄷ. ( )년", "○ ( )일\n설명만", "○ ( )일\nㄴ. ( )년"):
        with pytest.raises(SegmentationReview):
            _review_units(dict(d, passage=bad))


@pytest.mark.parametrize(
    "text,module,key",
    [
        ("공판조서의 열람", "process", "minutes"),
        ("공시송달의 효력", "process", "service"),
        ("소송비용 부담", "decision", "costs"),
        ("비용보상", "decision", "compensation"),
        ("판결의 경정결정", "decision", "correction"),
        ("유죄판결 이유에 증거의 요지를 기재", "decision", "reasons"),
        ("기간의 말일", "period", "calculation"),
    ],
)
def test_hint(text, module, key):
    d = suggest(text, "", "pmix", None)
    assert key in d["modules"][module]["issues"] and d["date_review"]


def test_weak():
    assert not {"process", "decision", "period"}.intersection(
        suggest("공판기일과 재판부, 판결, 기간", "", "pmix", None)["modules"]
    )


@pytest.mark.parametrize("doc,risk", [("indictment", ()), ("summons", ("unopposed",))])
def test_first_hearing(doc, risk):
    extra = {"prompt": True} if doc == "indictment" else {"unopposed": False}
    s = step(
        "service",
        document=doc,
        method="personal",
        recipient=True,
        effective="2026-11-06",
        hearing="2026-11-11",
        **extra,
    )
    assert s.findings["calendar_gap"] == 5 and s.risks == risk


def test_unrelated_and_out_of_order_service():
    d = case("decision_reasons")
    d["procedure"]["service"]["effective"] = "2026-12-09"
    with pytest.raises(ValueError):
        assess(**d)
    d = case("summary_service")
    d["special"]["formal"]["actor"] = "prosecutor"
    with pytest.raises(ValueError):
        assess(**d)


def test_warrant_date_options():
    stem = "체포적부심 후 구속영장 청구 시각은?"
    assert "period" in suggest("2026. 12. 16. 12:00", stem, "bail", None)["modules"]
    assert "period" not in suggest("2026. 12. 16. 12:00", "기간은?", "bail", None)["modules"]
