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


from law_rag.reasoning.compound_history import (
    EDITIONS,
    EFFECTIVE,
    EXCLUSION,
    exclusion,
    FORMER,
    KIND,
    DUTY,
    SWITCH,
    penalty_history,
    distinction,
)


def test_243_enactment_is_local_and_preserves_other_collisions():
    pins = {k: v[-1] for k, v in EDITIONS.items()}
    rows = {"cpa.308-2.0": dict(text=EXCLUSION)}
    h = [
        dict(day=EFFECTIVE, id=k, rows=rows if v[2] == "일부개정" else {})
        for k, v in EDITIONS.items()
    ]

    def verify(chain):
        return exclusion(chain, "2008-10-23", "2020-09-26", pins)

    assert verify(h)
    assert not verify(h[:-1])
    assert not verify(h + [dict(day=EFFECTIVE, id="other", rows=rows)])
    assert not verify(h + [dict(day="2010-03-01", id="later", rows={})])
    assert not exclusion(h, "2007-01-01", "2009-01-01", pins)


def test_243_amendment_requires_both_successor_provisions():
    def snapshot(day, **terms):
        return dict(
            day=day, id=day, rows={"cpa.457-2." + k: dict(text=t) for k, t in terms.items()}
        )

    old = snapshot("2015-01-01", **{"0": FORMER})
    new = snapshot(SWITCH, **{"1": KIND, "2": DUTY})
    assert penalty_history(book({}, history=[old, new]), "2016-01-01")
    for gap in (snapshot(SWITCH, **{"1": KIND}), snapshot("2017-12-01", **{"0": "다른 조항"})):
        assert not penalty_history(book({}, history=[old, gap, new]), "2016-01-01")


def test_243_changes_are_not_factual_distinctions():
    b = SimpleNamespace(
        tl=SimpleNamespace(docs={"a": {}, "b": {}}),
        alerts={"a": [("b", "a", "body", None, "change_review")]},
    )
    assert not distinction(b, "a")


from law_rag.reasoning.compound_review import evaluate, grouped


def test_244_grouped_claim_requires_all_operands_and_guard():
    b = book(
        {
            "94.0": "피고인은 법원에 구속된 피고인의 보석을 청구할 수 있다.",
            "96.0": "법원은 제95조의 규정에 불구하고 상당한 이유가 있는 때에는 직권 또는 제94조에 규정한 자의 청구에 의하여 결정으로 보석을 허가할 수 있다.",
        }
    )
    a = "법원은 직권에 의하여 결정으로 보석을 허가할 수 있다"
    c = "법원은 보석청구권자의 청구에 의하여 결정으로 보석을 허가할 수 있다"
    (p,) = grouped(b, a + " 그리고 아니다(" + c + ")")
    assert p["truth"] is False and len(p["derivation"]["trace"]) == 2
    assert not grouped(b, a + " 또는 법원이 결정한다")
    for state in ("held", "blocked", "veto"):
        assert evaluate(b, a, {}, state) == ([], [])


def test_244_reject_tampered_binding():
    from tools.run_compound244 import verify

    j = Join("claim", "2019-01-01", "test")
    j.add("a", True, [dict(day="2018-12-31", id="one", hash="original")])
    paths = j.conclude(atom("a"))
    verify(paths, "claim", "2019-01-01")
    with pytest.raises(ValueError):
        verify(paths, "changed", "2019-01-01")
    paths[0]["trace"][0]["hash"] = "altered"
    with pytest.raises(ValueError):
        verify(paths, "claim", "2019-01-01")


def test_244_frozen_accounting():
    from tools.run_compound244 import code, base, read, DATA, LOCK, STAGES
    from law_rag.reasoning.exam_live import digest

    lock = read(LOCK)
    report = read(DATA / "exam_compound244_scores.json")
    assert lock["code"] == code() and lock["baseline"] == digest(read(base.LOCK))
    assert lock["role"] == "development" and set(lock["predictions"]) == {"2019", "2020"}
    assert report["lock"] == digest(lock)
    for s in STAGES:
        row = report["overall"][s]
        missing = row["unresolved_per_question"]
        assert row["answered"] == missing["0"]
        assert sum(int(n) * v for n, v in missing.items()) == row["claims"] - row["confirmed"]
        for field in ("answered", "confirmed", "correct", "questions", "claims"):
            assert row[field] == sum(y[s][field] for y in report["years"].values())
    for r in report["diagnostics"].values():
        assert sum(r["entry"].values()) == sum(r["status"].values())
        assert r["entry"]["held"] == r["status"]["held"]
    for change in report["transitions"].values():
        assert not change["lost"] and not change["reversed"]
