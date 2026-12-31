import pytest
from law_rag.reasoning.compound_tree import atom, both, either, negate, parse, Formula, leaves


def test_239_scope_guards_and_no_short_circuit():
    f = parse("신청한 경우에는 (가이다 또는 나이다) 그리고 아니다(다이다).")
    assert f.direction == "if" and f.guard == atom("신청한")
    assert list(leaves(f.result)) == ["가이다", "나이다", "다이다"]
    assert f.result.evaluate({"가이다": True, "다이다": False}) is None
    assert f.result.evaluate({"가이다": True, "나이다": False, "다이다": False})
    assert parse("신청한 경우에만 가이다").direction == "only_if"
    assert parse("‘가 또는 나’이다").result.op == "atom"
    for s in (
        "가이다 또는 나이다 그리고 다이다",
        "갑 또는 을이다",
        "(가이다",
        "가이다 또는 ",
        "아니다()",
    ):
        with pytest.raises(ValueError):
            parse(s)


from law_rag.reasoning.compound_signed import Support, decide, implication


def test_240_no_converse_or_vacuous_entailment():
    a, b = atom("a"), atom("b")
    rule = Formula(b, a, "if")
    assert implication(rule, Formula(a, b, "only_if")) == "direct"
    assert not implication(rule, Formula(a, b, "if"), closed=True)
    assert not implication(rule, Formula(negate(b), negate(a), "if"), closed=True)
    contra = Formula(negate(a), negate(b), "if")
    assert not implication(rule, contra)
    assert implication(rule, contra, closed=True) == "contraposition"
    p = lambda k, v: Support(k, v, ("ref",), "same")
    rows = [p("b", False), p("a", True)]
    assert decide(rule, "same", rows)["truth"] is False
    assert decide(rule, "same", rows + [p("b", True)]) is None
    assert decide(rule, "other", rows) is None
    assert decide(rule, "same", [p("a", False), p("b", True)]) is None
    assert not decide(Formula(either(a, b)), "same", [p("a", True)])


from law_rag.reasoning.compound_exceptions import Provision, resolve


def test_241_no_default_when_exception_unknown():
    p = lambda k, v: Support(k, v, (k,), "s")
    restore = Provision(True, ("section3",), atom("restored"))
    other = Provision(False, ("section2",), atom("excluded"), (restore,))
    general = Provision(True, ("section1",), atom("eligible"), (other,))
    rows = [p("eligible", True)]
    assert not resolve("grant", "s", general, rows)
    assert resolve("grant", "s", general, rows + [p("excluded", False)]).value
    rows.append(p("excluded", True))
    assert not resolve("grant", "s", general, rows)
    assert not resolve("grant", "s", general, rows + [p("restored", False)]).value
    r = resolve("grant", "s", general, rows + [p("restored", True)])
    assert r.value and "section3" in r.evidence
    conflict = Provision(True, ("other",), atom("eligible"), (other, restore))
    assert not resolve("grant", "s", conflict, rows + [p("restored", True), p("restored", False)])
