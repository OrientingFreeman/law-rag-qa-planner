import pytest
from law_rag.reasoning.meaning_audit import inspect_loss, summary, digest


def test_221_first_loss_is_per_proposition():
    t = "신청이 있는 경우 법원은 신청인에게 해당 문서를 송부할 수 있다."

    def check(text, raw):
        audit = dict(
            query=digest([text, ""]),
            result="unmatched",
            candidates=[dict(source="p", document="d")],
        )
        inv = {"p": [dict(source="p", link=dict(document="d"), raw=x) for x in raw]}
        return inspect_loss(text, "", audit, inv)

    assert check(t, [])["first"] == "unbound"
    assert check("법원은 신청인에게 문서를 송부해야 한다.", [t])["first"] == "single"
    assert check(t, ["전혀 다른 문장이다."])["first"] == "overlap"
    a = dict(claim="x", loss=check(t, [t, t]))
    assert summary([a])["pairs"] == 2 and summary([a])["first"] == {"comparison": 1}
    with pytest.raises(ValueError):
        summary([a, a])
    with pytest.raises(ValueError):
        inspect_loss(t, "", {"query": "other"}, {})


from law_rag.reasoning.meaning_atom import terminal


@pytest.mark.parametrize(
    "end,family,sign",
    [
        ("할 수 있다", "permission", True),
        ("할 수 없다", "permission", False),
        ("하여야 한다", "duty", True),
        ("할 의무가 없다", "duty", False),
        ("할 필요가 없다", "need", False),
        ("적용되지 아니한다", "application", False),
        ("해당하지 않는다", "membership", False),
        ("의미한다", "definition", True),
    ],
)
def test_222_one_clause_keeps_terminal_force(end, family, sign):
    text = "절차에 관하여 기록을 제출" + end + ". "
    a = terminal(text)
    assert (a.family, a.positive) == (family, sign)
    assert a.ending.read(text) == end


def test_222_no_assertion_from_fragment_or_ambiguous_negative():
    for s in (
        "조건만 있는 경우",
        "할 수 있다",
        "법원이 하지 않을 수 있다.",
        "그 조치가 위법하지 않은 것은 아니다.",
    ):
        assert terminal(s) is None


from law_rag.reasoning.meaning_clauses import clauses, assertions


def test_223_quotes_brackets_and_connector_scope():
    text = "신청한 경우에는 ‘처분 또는 결정(동의하면 허가)’을 쓰면 안 된다. 다만, 열람할 수 있다."
    pieces = clauses(text)
    assert "".join(u.location.read(text) for u in pieces) == text
    assert [u.link for u in pieces] == ["if", "if", "sentence", "exception", "end"]
    assert len(pieces[1].embedded) == 2 and not assertions(text)
    assert len(clauses("신청하면서 서면을 제출할 수 있다.")) == 1
    assert len(assertions("신청을 할 수 있다. 법원은 송부해야 한다.")) == 2
    with pytest.raises(ValueError):
        clauses("처분(또는 서류]")


def test_223_do_not_erase_scoped_qualifications():
    for s, kind in (
        ("한 경우에만", "necessary"),
        ("있는 경우에도", "concession"),
        ("도달하기까지는", "time"),
        ("당사자이므로", "reason"),
    ):
        assert clauses("신청" + s + " 인정된다.")[0].link == kind


from law_rag.reasoning.meaning_frame import parse, compare


def test_224_elements_and_residual_words():
    t = "제1심에서 검사가 신청한 경우에는 법원은 기록을 송부할 수 있다."
    f = parse(t)
    assert f.verify(t)
    assert [p.read(t) for p in f.axes["actor"]] == ["검사", "법원"]
    assert f.axes["time"] and f.axes["procedure"] and f.axes["conditions"]
    assert compare(f, parse(t.replace("법원", "검사"))) is None
    assert compare(f, parse(t.replace("기록", "추가 기록"))) is None
    assert compare(f, parse(t.replace("할 수 있다", "해야 한다"))) is None
    with pytest.raises(ValueError):
        f.verify(t + "!")


def test_224_no_inversion_of_exception():
    s = "법원은 기록을 송부해야 한다."
    assert compare(parse(s), parse(s.replace("해야", "하여야"))) is True
    assert compare(parse(s), parse(s.replace("해야 한다", "할 의무가 없다"))) is False
    assert (
        compare(
            parse("신청한 경우에만 " + s),
            parse("신청한 경우에만 " + s.replace("해야 한다", "할 의무가 없다")),
        )
        is None
    )


from law_rag.reasoning.meaning_norm import Unit, statutes, Norms, projected, exclusion, objection
from tools.prepare_structure226 import decode, SOURCES


def unit(k, t):
    return Unit(k, t, "fixture", "2016-01-01")


def test_225_dated_paragraph_and_references():
    def version(day):
        return dict(
            law="005988",
            day=day,
            rows={"1.0": "법원은 기록을 제출해야 한다.", "2.0": "전항의 신청은 허용된다."},
            id="r",
        )

    old = version("2016-01-01")
    assert not statutes([old], "2015-01-01")
    with pytest.raises(ValueError):
        statutes([old, old], "2017-01-01")
    units = statutes([old], "2019-01-01")
    assert not list(Norms(units).match(old["rows"]["2.0"]))
    assert list(Norms(units).match(old["rows"]["1.0"]))[0][1] == 222
    with pytest.raises((ValueError, KeyError)):
        decode(SOURCES[0], b"<html></html>")


def test_225_timing_and_item_not_interchangeable():
    u = unit(
        "r.x",
        "상소 중의 사건에 관한 피고인의 구속, 보석, 구속집행정지의 결정은 소송기록이 도달하기까지는 원심법원이 이를 하여야 한다.",
    )
    s = "상소 중의 사건에 관한 피고인 구속의 결정은 소송기록이 도달하기까지는 원심법원이 해야 한다."
    assert projected(s, u)["truth"]
    for q in (
        s.replace("구속", "이송"),
        s.replace("원심", "상소"),
        s.replace("도달하기까지는", "도달하면"),
        s.replace("해야 한다", "할 수 있다"),
    ):
        assert not projected(q, u)


def test_225_exclusion_is_explicit_and_exact():
    u = {
        "cpa.310.0": unit(
            "cpa.310.0",
            "피고인의 자백이 그 피고인에게 불이익한 유일의 증거인 때에는 이를 유죄의 증거로 하지 못한다.",
        ),
        "summary.10": unit(
            "summary.10",
            "제10조(증거능력) 즉결심판절차에 있어서는 형사소송법 제310조, 제312조제3항 및 제313조의 규정은 적용하지 아니한다.",
        ),
    }
    q = "형사소송법 제310조는 즉결심판절차에 적용된다."
    assert (
        exclusion(q, u)["truth"] is False
        and exclusion(q.replace("적용된다", "적용되지 않는다"), u)["truth"]
    )
    assert not exclusion(q.replace("310", "311"), u)
    assert not exclusion(
        q, dict(u, **{"summary.10": unit("x", u["summary.10"].text.replace("310조", "310조제2항"))})
    )


def test_225_proviso_overrides_general_permission():
    r = "법 제296조제1항의 규정에 의한 이의신청은 법령의 위반이 있거나 상당하지 아니함을 이유로 하여 이를 할 수 있다. 다만, 법 제295조의 규정에 의한 결정에 대한 이의신청은 법령의 위반이 있음을 이유로 하여서만 이를 할 수 있다."
    units = {
        "r.135-2.0": unit("r.135-2.0", r),
        "cpa.296.1": unit(
            "cpa.296.1", "검사, 피고인 또는 변호인은 증거조사에 관하여 이의신청을 할 수 있다."
        ),
        "cpa.295.0": unit(
            "cpa.295.0",
            "법원은 제294조 및 제294조의2의 증거신청에 대하여 결정을 하여야 하며 직권으로 증거조사를 할 수 있다.",
        ),
    }
    q = "검사, 피고인 또는 변호인은 증거신청에 대한 법원의 결정에 대하여 법령의 위반이 있는 경우에 이의신청을 할 수 있다."
    assert objection(q, units)["truth"]
    assert not objection(q.replace("있는", "있거나 상당하지 아니한"), units)["truth"]
    assert not objection(q.replace("법원", "검사"), units)
    del units["cpa.295.0"]
    assert not objection(q, units)


from law_rag.reasoning.meaning_patterns import echo, single_ground, deadline, definition
from law_rag.reasoning.meaning_review import current
from law_rag.reasoning.meaning_scope import parallel_limits, indivisible


def test_225_court_echo_needs_a_complete_operative_statement():
    q = "법원이이미적법한방법으로심리를종결한뒤에공판의심리를재개하여피고인의증인신청에따라증인신문을해야하는것은아니다"
    h = "증인신청과증인신문의필요여부(소극)"
    b = "재량인것이고" + q + "."
    assert echo(q, h, b, {})[1]
    for changed in (b.replace("피고인", "검사"), b[:-1] + "고주장하였다.", b + "다만예외가있다."):
        assert not echo(q, h, changed, {})
    assert not echo(q, "", b, {})


def test_225_history_fails_on_reversion_and_same_day_uncertainty():
    def row(day, text):
        return dict(day=day, id=day, rows={"x": dict(text=text)})

    u = {"x": unit("x", "신청 할 수 있다.")}
    h = [row("2010-01-01", "신청할 수 있다."), row("2016-01-01", "신청할 수 있다.")]

    def link(v):
        return current("x", "2012-01-01", "2019-01-01", u, v, {})

    assert link(h) and not link(h[1:])
    for day in ["2010-01-01", "2013-01-01"]:
        assert not link(h + [row(day, "신청하지 못한다.")])


def test_225_sole_ground_requires_identical_parties_and_limited_condition():
    h = "수사기관의일방적인처분과피고인또는피의자의접견교통을금지할수있는지여부(소극)"
    b = "피고인또는피의자와접견.신체구속을당한사람이그변호인을신뢰하였다는등의사정만으로그변호인의신체구속을당한사람과의접견교통을금지하는것이정당화될수는없다."
    q = "구속피의자가변호인을신뢰하였다는사정만으로수사기관이그변호인의구속피의자와의접견교통을금지하는것은정당화될수없다"
    assert single_ground(q, h, b, {})[1]
    assert not single_ground(q.replace("없다", "있다"), h, b, {})[1]
    for v in (
        q.replace("사정만으로", "사정으로"),
        q.replace("신뢰", "의심"),
        q.replace("피의자와", "피고인과"),
    ):
        assert not single_ground(v, h, b, {})


def test_225_scope_relation_is_directional():
    h = "상상적경합의관계에있는갑죄와을죄중을죄의공소시효가완성된경우갑죄의공소시효까지완성된것으로볼수있는지여부(소극)"
    b = "공소시효를적용함에있어서는각죄마다따로따져야할것인바자료를제출한경우에성립하는갑죄와을죄는상상적경합의관계에있으므로을죄의공소시효가완성되었다고하여그죄와상상적경합관계에있는갑죄의공소시효까지완성되는것은아니다"
    q = "자료를제출한행위가갑죄와을죄의상상적경합이되는경우을죄의공소시효가완성되면갑죄의공소시효도완성된다"
    assert parallel_limits(q, h, b, {})[1] is False
    for v in (
        q.replace("되면갑", "되면을"),
        q.replace("상상적", "실체적"),
        q.replace("제출", "제작"),
    ):
        assert not parallel_limits(v, h, b, {})


from tools.run_structure226 import confirm, unchanged
from types import SimpleNamespace


def test_226_no_different_baselines_or_mutable_evidence():
    with pytest.raises(ValueError):
        unchanged({"records": {"215": [], "2b": [1], "9b": []}})
    t = "법원은 기록을 제출해야 한다."
    u = unit("r.x", t)
    paths = list(Norms({u.id: u}).match(t))
    paths[0][0]["frame"] = parse(t).verify(t)
    engine = SimpleNamespace(tl=SimpleNamespace(day="2020-01-01"), review=lambda *args: (paths, {}))
    assert confirm(t, paths, engine)
    with pytest.raises(ValueError):
        confirm(t + "!", paths, engine)
    paths[0][0]["trace"][0]["day"] = "2024-01-01"
    with pytest.raises(ValueError):
        confirm(t, paths, engine)


def test_226_quoted_time_and_explicit_exclusion():
    head = "전기통신의송·수신과동시에이루어지는경우만을의미하고이미수신이완료된전기통신의내용을지득하는등의행위는포함되지않는다"
    q = "「통신비밀보호법」상‘전기통신의감청’은이미수신이완료된전기통신의내용을지득하는경우를의미한다"
    b = "통신비밀보호법제2조제3호및제7호" + head
    assert definition(q, head, b, {})[1] is False
    assert not definition(q.replace("완료된", "진행중인"), head, b, {})
    assert not definition(q, head, "", {})


def test_226_retrial_requires_both_conditions():
    h = "제1심판결이선고된이상동판결이확정되어이에대한재심소송절차가진행중에있다하여공소취소를할수없다"
    b = "형사소송법제255조제1항에의하면제1심판결의선고전까지취소할수있다.재심절차중에있어서의공소취소는이를할수없는것으로본원심판단은정당하다"
    q = "제1심판결이선고되어확정되었고제1심의확정판결에대한재심소송절차가진행중인경우에는공소취소가허용되지않는다"
    assert deadline(q, h, b, {})[1]
    assert not deadline(q.replace("확정되었고", "선고되었고"), h, b, {})
    assert not deadline(q, h, b.replace("전까지", "이후에"), {})


from law_rag.reasoning.meaning_review import Reviewer
from tools.run_structure226 import STAGES, DATA, LOCK, base, code, read
from law_rag.reasoning.doctrine_lineage import Timeline


def test_226_context_and_future_do_not_supply_evidence():
    r = dict(
        law="005988",
        id="sample",
        day="2016-01-01",
        rows={"7.0": "법원은 해당 서류를 송부해야 한다."},
    )

    def review(day):
        return Reviewer(Timeline({}, day, [], {}), {"x": r}, [dict(day="2015-01-01")], {})

    q = r["rows"]["7.0"]
    assert not review("2015-12-31").review(q, "")[0]
    engine = review("2016-01-01")
    assert not engine.review(q, "다른 사례")[0]
    first = engine.review(q, "")[0]
    assert first and not engine.review(q.replace("법원", "검사"), "")[0]
    assert first == engine.review(q, "")[0]


def test_226_anchored_evidence_requires_independent_issue_and_history():
    t = "법원이이미적법한방법으로심리를종결한뒤에공판의심리를재개하여피고인의증인신청에따라증인신문을해야하는것은아니다"
    doc = dict(
        day="2015-01-01",
        ref="2014도1",
        kind="판결",
        refs="",
        summary="",
        issue="증인신청과증인신문의필요여부(소극)",
        body="【이 유】 재량인 것이고 " + t + ". 다음 판단이다.",
        articles="",
    )
    v = dict(
        id="test",
        day="2013-01-01",
        law="001671",
        rows={k: dict(text="예시") for k in ("cpa.294.1", "cpa.295.0", "cpa.305.0")},
    )

    def engine(warnings, case):
        return Reviewer(Timeline({"p": case}, "2017-01-01", [], warnings), {"l": v}, [v], {})

    assert engine({}, doc).review(t, "")[0]
    assert not engine({"2014도1": "2016-01-01"}, doc).review(t, "")[0]
    for case in (
        dict(doc, issue=""),
        dict(doc, body=doc["body"] + t + "."),
        dict(doc, kind="전원합의체"),
    ):
        assert not engine({}, case).review(t, "")[0]


def test_226_locked_results_and_denominators():
    lock = read(LOCK)
    scores = read(DATA / "exam_structure226_scores.json")
    assert lock["code"] == code() and lock["role"] == "development" and lock["version"] == 226
    assert lock["baseline"] == digest(read(base.LOCK))
    assert scores["lock"] == digest(lock)
    assert (
        set(lock["predictions"])
        == set(scores["years"])
        == set(scores["diagnostics"])
        == {"2019", "2020"}
    )
    assert scores["overall"]["220"] == read(DATA / "exam_extract220_scores.json")["overall"]["215"]
    assert scores["transitions"]["220-226"] == dict(added=16, lost=0, reversed=0, shared=89)
    for year, d in scores["diagnostics"].items():
        entry = d["entry"]
        assert sum(entry["first"].values()) == sum(d["status"].values()) == entry["total"]
        assert sum(d["remaining"].values()) + d["stats"]["provable"] == entry["total"]
        assert sum(d["methods"].values()) == d["stats"]["provable"]
        a, b = (scores["years"][year][s] for s in ("220", "226"))
        assert b["confirmed"] - a["confirmed"] == d["stats"]["provable"]
        assert b["answered"] - a["answered"] == d["stats"]["closable"]
    for stage in STAGES:
        s = scores["overall"][stage]
        gaps = s["unresolved_per_question"]
        assert s["answered"] <= gaps["0"]
        assert s["questions"] == sum(gaps.values()) == 40
        assert s["confirmed"] + sum(int(n) * k for n, k in gaps.items()) == 159
        assert s["conflicts"] == 0
    assert s["answered"] == s["correct"] == 14
    assert s["confirmed"] == s["agreement"]["correct"] == 105
