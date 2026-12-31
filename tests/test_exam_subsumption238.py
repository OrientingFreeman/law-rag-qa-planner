import pytest
from law_rag.reasoning.subsumption_audit import diagnose, digest


def test_first_barrier_is_diagnostic_only():
    s = "구속된 피고인은 보석을 청구할 수 있다."
    assert diagnose(s, dict(status="held"), None, {}) == dict(first="held")
    old = dict(status="unmatched", identity=digest(s), candidates=[])
    row = dict(query=dict(identity=digest(s)), ranks=dict(hybrid=["a"]))
    docs = {"a": dict(issue=s, summary="")}
    assert diagnose(s, old, row, docs)["first"] == "no_aligned_reasons"
    old["candidates"] = [("a", "hash")]
    assert diagnose(s, old, row, docs)["first"] == "unverified_elements"
    with pytest.raises(ValueError):
        diagnose(s + "?", old, row, docs)
    assert diagnose(s, dict(old, status="veto"), row, docs)["first"] == "veto"


from law_rag.reasoning.subsumption_rank import rank
from law_rag.reasoning.passage_query import query


def test_rank_keeps_lexical_and_rejects_future():
    q = query("보강증거가 될 수 있다.")
    docs = {
        str(i): dict(issue="보강증거", summary="", articles="", day="2019-01-01") for i in range(30)
    }
    b = list(docs)[:20]
    rows = dict(bm25=b, dense=list(docs)[10:], hybrid=list(reversed(b)))
    keys = rank(q, rows, docs, "2020-01-01")
    assert keys[:20] == b and len(set(keys)) == 25
    docs["29"]["day"] = "2021-01-01"
    with pytest.raises(ValueError):
        rank(q, rows, docs, "2020-01-01")


from law_rag.reasoning.subsumption_rules import Element, Schema, extract


def fixture():
    return dict(
        issue="대리의 효력",
        summary="[다수의견] 신청은 무효이다. [반대의견] 유효하다.",
        kind="전원합의체 판결",
        day="2019-01-01",
        body="【이 유】 대리인이 신청한 경우이다. 신청은 무효이다. 주문과 같이 판결한다. 반대의견 신청은 유효하다.",
    )


def spec():
    return Schema(
        "validity",
        "대리의효력",
        "22.0",
        (Element("actor", "대리인이", "대리인이"), Element("act", "신청하면", "신청한경우")),
        "신청은무효이다",
        False,
        "유효하다",
        "무효이다",
        "신청은무효이다",
    )


def test_majority_needs_both_sections_and_a_delimiter():
    d = fixture()
    frame = extract(d, spec())
    assert frame["majority"] and len(frame["conditions"]) == 2
    for s, t in [
        ("신청은 무효이다", "신청은 유효하다"),
        ("주문과 같이", ""),
        ("대리인이", "피고인이"),
        ("주문과", "다만 특별한 사정은 예외이다. 주문과"),
    ]:
        assert not extract(dict(d, body=d["body"].replace(s, t)), spec())
    assert not extract(dict(d, summary="[반대의견] 신청은 무효이다."), spec())


from dataclasses import replace
from law_rag.reasoning.subsumption_match import match


def test_slot_scoped_negation_and_ambiguity():
    a = replace(spec(), positive="@valid@", negative="@void@")
    s = "대리인이 신청하면 "
    assert match(s + "효력이 인정된다.", a)["positive"]
    assert not match(s + "효력이 없다.", a)["positive"]
    for t in (
        "효력이 없을 수 있다",
        "유효하다고 볼 수 없다",
        "반드시 유효하다",
        "무효이다. 예외가 있다",
    ):
        assert not match(s + t, a)
    assert not match(s + "유효하다", replace(a, negative="@valid@"))
    assert not match("신청하면 유효하다", a)


from law_rag.reasoning.subsumption_engine import apply, statute, CATALOG, NOTICE
from law_rag.reasoning.subsumption_catalog import TRIAL


def test_all_slots_required():
    d = fixture()
    frame = extract(d, spec())
    assert apply("대리인이 신청하면 무효이다", spec(), frame)
    assert not apply(
        "대리인이 신청하면 무효이다", spec(), dict(frame, conditions=frame["conditions"][:1])
    )
    assert len({a.relation for a in CATALOG}) == len(CATALOG)


def test_statutory_metadata_never_hides_amendments():
    text = "제1심법원에서 증거로 할 수 있었던 증거는 항소법원에서도 증거로 할 수 있다."

    def row(y, t):
        return dict(id=y, day=y, rows={"cpa.364.3": dict(text=t)})

    h = [row("1998", text + "<신설 1963ㆍ12ㆍ13>"), row("2001", text)]
    assert statute(h, "364.3", "1999", "2002")
    for t in ("", "다만 예외가 있다.", "<개정 1999>"):
        assert not statute(
            h + [row("2000", text.replace("있다", "없다") + t)], "364.3", "1999", "2002"
        )


def test_actors_and_effects_are_not_reversible():
    from law_rag.reasoning.subsumption_match import expand
    import re

    assert re.fullmatch(
        expand("법원이피고인에대한공소장부본이송달되지않아서"),
        "법원이피고인에게공소장부본을송달하지않아",
    )
    assert not re.fullmatch(
        expand("법원이피고인에대한공소장부본이송달되지않아서"),
        "법원이검사에게공소장부본을송달하지않아",
    )
    assert not re.fullmatch(expand("@may@"), "해야한다")


def test_public_service_cutoff_and_missing_effort():
    f = dict(
        relation=NOTICE.relation,
        holding=NOTICE.holding,
        conditions=[(e.axis, True) for e in NOTICE.elements],
    )
    t = "제1심 공판절차 중 법정형이 10년 이하의 금고인 Z죄로 공소제기된 피고인에 대한 송달불능보고서가 접수된 때부터 6개월이 지나도록 기타 필요한 조치를 취하였음에도 피고인의 소재를 확인할 수 없는 경우 피고인에 대한 송달은 공시송달의 방법에 의한다."
    assert apply(t, NOTICE, f)["ceiling_years"] == 10
    for old, new in [
        ("10년", "11년"),
        ("6개월", "5개월"),
        ("제1심", "항소심"),
        ("필요한 조치를", ""),
    ]:
        assert not apply(t.replace(old, new), NOTICE, f)


def test_238_counterfactual_on_different_wording():
    sc = next(a for a in CATALOG if a.relation == "victim_autonomy")
    s = "반의사불벌죄에서 피해자는 의사능력이 있으면 피고인에 대한 처벌을 원하지 않는다는 의사표시를 혼자서 "
    assert match(s + "하는 것이 가능하다.", sc)["positive"]
    assert not match(s + "하지 못한다.", sc)["positive"]
    assert not match(s.replace("있으면", "없어도") + "할 수 있다.", sc)
    assert not match(s.replace("피해자는", "피해자의 친족은") + "할 수 있다.", sc)


def test_238_lower_court_statement_is_not_confirmation():
    d = dict(
        fixture(),
        kind="판결",
        summary="",
        body="【이 유】 원심은 대리인이 신청한 경우라고 보았다. 신청은 무효이다.",
    )
    assert not extract(d, replace(spec(), summary=""))
    assert not extract(d, replace(spec(), summary="", mode="affirmed"))


def test_238_replay_lock_and_accounting():
    from tools.run_subsumption238 import DATA, LOCK, read, base, code, STAGES

    lock = read(LOCK)
    report = read(DATA / "exam_subsumption238_scores.json")
    assert lock["baseline"] == digest(read(base.LOCK)) and lock["code"] == code()
    assert lock["role"] == "development" and report["lock"] == digest(lock)
    assert set(lock["searches"]) == set(lock["predictions"]) == {"2019", "2020"}
    for stage in STAGES:
        r = report["overall"][stage]
        assert r["answered"] == r["unresolved_per_question"]["0"]
        assert (
            sum(int(k) * v for k, v in r["unresolved_per_question"].items())
            == r["claims"] - r["confirmed"]
        )
        assert r["correct"] == sum(y[stage]["correct"] for y in report["years"].values())
    change = report["transitions"]["232-238"]
    assert change["lost"] == change["reversed"] == 0
    assert change["added"] == sum(
        x["status"].get("proved", 0) for x in report["diagnostics"].values()
    )
    for x in report["diagnostics"].values():
        assert sum(x["entry"].values()) == sum(x["status"].values())
        for name in ("held", "blocked", "veto"):
            assert x["entry"].get(name) == x["status"].get(name)
