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
