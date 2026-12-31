import pytest
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.logic_audit import diagnose


def test_205_tracks_raw_positions_even_on_review():
    q = "전항의 경우에는 신청 또는 청구를 할 수 있다."
    d = dict(text=digest(q), held=True, reason="review", axes=[], nearest=None, claim="x")
    a = diagnose(q, "", d)
    assert a["status"] == "grammar" and a["held"] and a["needs"] == "independent_review"
    assert [q[i:j] for i, j, k in a["markers"]] == ["전항", "경우", "또는"]
    with pytest.raises(ValueError):
        diagnose(q + "!!", "", d)


from law_rag.reasoning.logic_tree import expression, parse_tree


def test_206_nested_and_or_and_not_require_every_atom():
    tree = expression("(신청이있다또는동의가있다)그리고이의가없다")
    assert tree.op == "and" and tree.parts[0].op == "or"
    facts = {"신청이있다": True, "이의가있다": False}
    assert tree.evaluate(facts) is None
    assert tree.evaluate(dict(facts, 동의가있다=False)) is True
    assert tree.evaluate(dict(facts, 동의가있다=False, 이의가있다=True)) is False
    with pytest.raises(ValueError):
        expression("신청이있다또는동의가있다그리고이의가없다")


def test_206_nested_scope_and_lists():
    t = parse_tree(
        "신청이 있거나 동의가 있는 경우에는 기간이 지난 경우에만 법원은 기록을 송부해야 한다."
    )
    assert t.op == "if" and t.parts[0].op == "or" and t.parts[1].op == "only_if"
    assert parse_tree("검사 또는 변호인은 신청할 수 있다.").op == "atom"
    assert parse_tree("신청이 있는 경우에는") is None
    assert parse_tree("‘구속된 때에는 법원은 석방해야 한다.") is None


from law_rag.reasoning.logic_scope import scoped


def test_207_exception_and_explicit_nested_exception():
    s = "신청이 있는 경우에는 송부할 수 있다. 다만, 이의가 있는 경우에는 그러하지 아니하다."
    r = scoped(s)
    assert r.applicable({"신청이있는": True}) is None
    assert r.applicable({"신청이있는": True, "이의가있는": True}) is None
    assert r.applicable({"신청이있는": True, "이의가있는": False}).text == "송부할수있다"
    assert scoped(s + " 다만, 승인이 있는 경우에는 송부해야 한다.") is None
    r = scoped(s + " 다만, 그 경우에도 승인이 있는 경우에는 송부해야 한다.")
    for a, b, c, want in [
        (True, True, True, "송부해야한다"),
        (True, False, True, "송부할수있다"),
        (False, True, True, None),
        (True, True, False, None),
    ]:
        x = r.applicable({"신청이있는": a, "이의가있는": b, "승인이있는": c})
        assert (x.text if x else None) == want


def test_207_special_circumstances_and_necessity():
    r = scoped("특별한 사정이 없는 한, 제출해야 한다.")
    assert r.applicable({}) is None and r.applicable({"특별한사정이있는": False})
    assert scoped("신청이 있는 경우에만 제출할 수 있다.").applicable({"신청이있는": True}) is None
