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


from types import SimpleNamespace
from law_rag.reasoning.compound_sources import Book, Join
from law_rag.reasoning.compound_relations import review


def book(rows, docs=None, history=None, edges=()):
    tl = SimpleNamespace(day="2020-01-01", docs=docs or {}, edges=edges, held=set())
    edition = dict(
        id="law", day="2019-01-01", rows={"cpa." + k: dict(text=v) for k, v in rows.items()}
    )
    return Book(tl, history or [edition])


def test_242_joint_statute_projection_retains_condition_and_both_routes():
    laws = {
        "94.0": "피고인은 법원에 구속된 피고인의 보석을 청구할 수 있다.",
        "96.0": "법원은 제95조의 규정에 불구하고 상당한 이유가 있는 때에는 직권 또는 제94조에 규정한 자의 청구에 의하여 결정으로 보석을 허가할 수 있다.",
    }
    s = "법원은 상당한 이유가 있는 때에는 보석청구권자의 청구 또는 직권에 의하여 결정으로 보석을 허가할 수 있다."
    (p,) = review(book(laws), s)
    assert p["truth"] and set(p["ids"]) == {"cpa.94.0", "cpa.96.0"}
    assert "grant_with_sufficient_grounds" in p["derivation"]["trace"]
    assert not review(book({"96.0": laws["96.0"]}), s)
    for replacement in ["반드시", "상당한 이유가 없는 때에도", "언제나"]:
        assert not review(book(laws), s.replace("상당한 이유가 있는 때에는", replacement))
    assert not review(book(laws), s.replace("할 수 있다", "해야 한다"))


def test_242_date_and_conflict_block_join():
    j = Join("claim", "2019-01-01", "test")
    with pytest.raises(ValueError):
        j.add("a", True, [{"day": "2020-01-01"}])
    j.add("a", True, [{"day": "2018-01-01"}])
    j.add("a", False, [{"day": "2018-01-02"}])
    assert not j.conclude(atom("a"))
