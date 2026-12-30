from dataclasses import replace
from types import SimpleNamespace
import pytest

from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_fact_bindings import apply_condition, extract


def law(text, key="cpa.1.1", day="2018-01-01", source="l1", status="new"):
    return Unit(key, key, "", text, source, day, status)


def test_require_every_fact_and_match_effect():
    u = law("피고인이 성년이며 신청이 있는 경우에는 법원은 결정을 통지해야 한다.")
    yes = "법원은 결정을 통지해야 한다."
    f = extract("피고인이 성년이다. 신청이 있다.")
    assert apply_condition(u, f, yes)["truth"]
    assert len(apply_condition(u, f, yes)["facts"]) == 2
    assert not apply_condition(u, f, "검사는 결정을 통지해야 한다.")
    assert not apply_condition(u, extract("피고인이 성년이다."), yes)
    assert apply_condition(u, f, "법원은 결정을 통지할 수 없다.")["truth"] is False


@pytest.mark.parametrize(
    "text",
    [
        "신청이 있다고 주장한다.",
        "신청이 있다. 신청이 없다.",
        "신청이 없다.",
        "신청이 있다면 어떠한가?",
        "신청이 있거나 동의한다.",
    ],
)
def test_disputed_or_missing_facts_never_complete_a_guard(text):
    assert extract(text).test("신청이있다") is not True


from law_rag.reasoning.exam_clock import stamps, compare_clock, calendar_rules


def test_time_order_and_cross_midnight_boundary():
    passage = (
        "甲은 2020년 2월 28일 23시 10분에 체포되었다. 甲은 2020년 3월 1일 23시 10분에 석방되었다."
    )
    e = stamps(passage)
    assert compare_clock(e, "甲의 체포는 甲의 석방보다 앞선다.")["truth"]
    assert compare_clock(e, "甲의 체포부터 甲의 석방까지 48시간 이내이다.")["truth"]
    assert not compare_clock(e, "甲의 체포부터 甲의 석방까지 48시간을 초과한다.")["truth"]
    assert not compare_clock(e, "乙의 체포는 甲의 석방보다 앞선다.")
    assert not compare_clock(stamps(passage + " " + passage), "甲의 체포는 甲의 석방보다 앞선다.")
    assert not compare_clock(
        stamps(passage.replace("28일", "31일")), "甲의 체포는 甲의 석방보다 앞선다."
    )
    assert not compare_clock(e, "甲의 구속기간은 적법하다.")


def test_calendar_requires_both_anchors():
    first = law(
        "기간의 계산. 단, 시효와 구속기간의 초일은 시간을 계산함이 없이 1일로 산정한다.", "cpa.66.1"
    )
    last = law(
        "기간의 말일이 공휴일 또는 토요일에 해당하는 날은 기간에 산입하지 아니한다. 단, 시효와 구속의 기간에 관하여서는 예외로 한다.",
        "cpa.66.3",
    )
    claim = "구속기간을 계산할 때에는 초일은 시간을 계산함이 없이 1일로 산정하며 구속기간의 말일이 공휴일 또는 토요일에 해당하는 날인 경우에도 기간에 산입한다."
    assert not calendar_rules({first.key: first}, claim)
    units = {u.key: u for u in (first, last)}
    assert calendar_rules(units, claim)[0]["truth"]
    assert not calendar_rules(units, claim.replace("구속", "항소"))
    assert not calendar_rules(units, claim.replace("구속", "시효", 1))


from law_rag.reasoning.exam_roles import instantiate


def test_bind_actor_before_comparing_predicates():
    assert (
        instantiate("甲은 검사이다.", "甲은 결정을 통지해야 한다.")[0]
        == "검사는 결정을 통지해야 한다."
    )
    assert (
        instantiate("변호인 乙이 출석했다.", "乙이 출석해야 한다.")[0] == "변호인이 출석해야 한다."
    )


@pytest.mark.parametrize(
    "facts,claim",
    [
        ("", "피고인 甲은 출석해야 한다."),
        ("甲은 검사이다.", "피고인 甲은 출석해야 한다."),
        ("甲은 검사이다. 甲은 피고인이다.", "甲은 출석해야 한다."),
        ("甲은 피고인이다. 乙은 피고인이다.", "甲은 출석해야 한다."),
        ("甲은 검사이다.", "甲은 乙에게 통지해야 한다."),
        ("甲은 검사라고 주장한다.", "甲은 출석해야 한다."),
    ],
)
def test_no_party_guess(facts, claim):
    assert instantiate(facts, claim) is None


from law_rag.reasoning.exam_guards import exception_proof, mandatory_counsel


def test_nested_exception_cannot_skip_outer_guard():
    u = law(
        "법원은 결정을 통지해야 한다. 단, 신청이 있는 때에는 그러하지 아니하다. 다만, 동의가 있는 때에는 법원은 결정을 통지해야 한다."
    )
    t = "법원은 결정을 통지해야 한다."
    assert exception_proof(u, extract("신청이 없다."), t)["branch"] == 0
    assert exception_proof(u, extract("신청이 있다. 동의가 없다."), t)["truth"] is False
    assert exception_proof(u, extract("신청이 있다. 동의가 있다."), t)["branch"] == 2
    assert exception_proof(u, extract("신청이 있다."), t) is None
    assert exception_proof(u, extract("동의가 있다."), t) is None


def test_listed_condition_needs_shared_prerequisite():
    u = replace(
        law(
            "다음 각 호의 어느 하나에 해당하는 경우에 변호인이 없는 때에는 법원은 직권으로 변호인을 선정하여야 한다. 1. 피고인이 미성년자인 때",
            "cpa.33.1",
        ),
        items=True,
    )
    t = "법원은 직권으로 변호인을 선정해야 한다."
    f = "피고인이 미성년자이다."
    assert not mandatory_counsel({u.key: u}, extract(f), t)
    assert mandatory_counsel({u.key: u}, extract(f + " 변호인이 없다."), t)["truth"]
    assert not mandatory_counsel({u.key: u}, extract(f + " 변호인이 없다. 변호인이 있다."), t)


from law_rag.reasoning.exam_links import linked_claims


def test_bound_reference_must_exist_in_same_edition():
    a = law("제83조의 규정은 압수ㆍ수색영장의 집행에 준용한다.", "cpa.115.2")
    b = law("검사는 관할구역 외에서 구속영장의 집행을 지휘할 수 있다.", "cpa.83.1")
    t = b.text.replace("구속영장", "압수·수색영장")
    assert linked_claims({a.key: a, b.key: b}, t)[0]["ids"] == [a.key, b.key]
    assert not linked_claims({a.key: a}, t)
    assert not linked_claims({a.key: a, b.key: replace(b, source="other")}, t)
    assert not linked_claims({a.key: a, b.key: b}, t.replace("검사", "법원"))


def test_operative_order_only_and_its_counterstatement():
    a = law(
        "검사는 제262조제2항제2호의 결정에 따라 공소를 제기한 때에는 이를 취소할 수 없다.",
        "cpa.264-2.0",
    )
    b = law(
        "법원은 재정신청서를 송부받는다. 2. 신청이 이유 있는 때에는 사건에 대한 공소제기를 결정한다.",
        "cpa.262.2",
    )
    t = "재정신청에서 법원의 공소제기 결정에 따라 공소가 제기된 경우 검사는 공소를 취소할 수 있다."
    assert not linked_claims({a.key: a, b.key: b}, t)[0]["truth"]
    assert not linked_claims({a.key: a, b.key: b}, t.replace("법원", "검사"))
    assert not linked_claims({a.key: a, b.key: replace(b, text="신청을 기각한다.")}, t)


from law_rag.reasoning.exam_analogies import (
    permitted,
    Passage,
    inverse,
    surface,
    SOURCE_FILE,
    SOURCE_PIN,
    PASSAGES,
)
from law_rag.reasoning.exam_live import digest
import json


def test_passage_registry_has_only_source_metadata():
    cases = json.loads(SOURCE_FILE.read_text())
    assert digest(cases) == SOURCE_PIN
    assert {p.key for p in PASSAGES} | {"p604753.1", "p199857.2"} == set(cases)
    assert all(set(x) == {"source_hash", "day", "docket"} for x in cases.values())


def test_pinned_scope_blocks_change_review_or_future():
    u = law("법원은 통지할 수 있다.", "p001.1", source="p001", status="precedent_review")
    m = dict(source_hash=digest([u.title, u.text]), day=u.day, docket=u.ref)
    engine = SimpleNamespace(day="2019-01-01", changed=set())
    assert permitted(u, m, engine)
    assert not permitted(replace(u, text="다른 내용"), m, engine)
    assert not permitted(replace(u, status="discovery"), m, engine)
    engine.changed.add(u.ref)
    assert not permitted(u, m, engine)
    engine.changed.clear()
    engine.day = "2017-12-31"
    assert not permitted(u, m, engine)


def test_only_local_edits_keep_prerequisites_and_subject():
    u = law("검사가 동의한 경우에만 법원은 통지할 수 있다.")
    p = Passage(u.key, "검사가", edits=(("통지", "고지"),))
    forms, _ = p.variants(u)
    assert surface("법원은 고지할 수 있다.") not in forms
    assert surface("검사가 동의한 경우에만 법원은 고지할 수 있다.") in forms
    assert inverse(surface(u.text)) == "검사가동의한경우에만법원은통지할수없다"
    with pytest.raises(ValueError):
        p.variants(replace(u, text=u.text * 2))


from law_rag.reasoning.exam_asof import AsOf, temporal_claims
from law_rag.reasoning.exam_independent import proof


def snapshot(unit):
    return dict(
        day=unit.day, id=unit.source, rows={unit.key: dict(text=unit.text, title=unit.title)}
    )


def test_only_immediately_preceding_compatible_snapshot():
    u = law("재판의 집행은 정지된다.", key="cpa.999.1", status="edition_review")
    e = SimpleNamespace(
        day="2018-02-01", bank=SimpleNamespace(edition=snapshot(u)), sources={u.key: u}
    )
    old = snapshot(replace(u, text="재판의 집행은정지된다.", source="l0", day="2016-01-01"))
    now = snapshot(u)
    future = snapshot(replace(u, source="l2", day="2018-02-02"))
    changed = snapshot(
        replace(u, source="lc", day="2017-01-01", text="재판의 집행은 정지되지 않는다.")
    )
    p = proof("strict", True, [u])
    assert AsOf(e, [old, now, future]).provenance(p)[0]["prior"]["source"] == "l0"
    assert AsOf(e, [old, now]).provenance(dict(p, hashes=["bad"])) is None
    for docs in ([now, future], [old, changed, now], [dict(old, rows={}), now]):
        assert AsOf(e, docs).provenance(p) is None
    for docs in ([], [old], [old, now, now]):
        with pytest.raises(ValueError):
            AsOf(e, docs)
    old["rows"][u.key]["caution"] = True
    assert not AsOf(e, [old, now]).units


def test_appeal_requires_both_windows():
    u = law(
        "즉시항고의 제기기간 내와 그 제기가 있는 때에는 재판의 집행은 정지된다.", key="cpa.410.0"
    )
    assert temporal_claims({u.key: u}, u.text)[0]["truth"]
    assert not temporal_claims({u.key: u}, u.text.replace("제기기간 내와 ", ""))
    assert not temporal_claims({}, u.text)
