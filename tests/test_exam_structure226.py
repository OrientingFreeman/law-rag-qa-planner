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
