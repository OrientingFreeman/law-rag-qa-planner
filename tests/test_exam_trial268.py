import pytest

from law_rag.reasoning.trial268_facts import Scene


def test_observations_and_bound_roles():
    s = Scene(
        "법원은 기록을 검토하였다.",
        "乙은 피고인이다. 그 사람은 구속되었다. 乙에게는 변호인이 없다.",
    )
    assert s.resolved() == ("피고인은구속되었다", "피고인에게는변호인이없다")
    assert s.facts[-1].negative and s.facts[-1].recipients == ("乙",)
    assert len(s.audit()["facts"]) == 3 and s.effect.origin == "claim"
    assert Scene("효력은 없다.", "甲은 증인이다. 乙은 증인이다.").resolved() is None
    assert (
        Scene("효력은 없다.", "甲은 검사이다. 乙은 증인이다. 그 사람은 진술했다.").resolved()
        is None
    )


def test_observations_protect_quotes():
    s = Scene("甲은 ‘사과하였다.’라고 진술하였다. 기록이 있다.")
    assert len(s.facts) == 1 and s.facts[0].events == ("진술",)
    with pytest.raises(ValueError):
        Scene("甲은 ‘진술하였다.")


def test_guard_states():
    from law_rag.reasoning.trial268_match import status, atom

    yes = atom("피고인이구속되었다")
    no = atom("피고인은구속되지않았다")
    assert status(yes, [atom("피고인은구속됐다")]) == "met"
    assert status(yes, [no]) == "failed"
    assert status(yes, []) == "missing"
    assert status(yes, [], {"custody"}) == "dependent"
    assert status(yes, [yes, no]) == "conflict"
    assert atom("피고인에게는변호인이없다") == atom("변호인이없다")
    assert atom("피의자에게는변호인이없다") != atom("변호인이없다")


from law_rag.reasoning.trial268_chain import derive, Edge, Fact, opinions


def test_chain_needs_verified_roots_and_no_contradiction():
    sources = (dict(id="example", day="2019-01-01", hash="bound"),)
    a, b, c, d = map(Fact, "abcd")
    rules = [Edge((a, b), c, sources), Edge((c,), d, sources)]
    day = "2020-01-01"
    assert derive([a, b], rules, d, day)[0]
    assert not derive([a, b], rules, Fact("d", False), day)[0]
    assert not derive([a], rules, d, day)
    assert not derive([a, b], rules + [Edge((a,), Fact("c", False), sources)], d, day)
    assert not derive([a], rules + [Edge((d,), b, sources)], d, day)
    with pytest.raises(ValueError):
        derive([a, b], rules, d, "2018-01-01")


def test_fact_chain_requires_specific_effect_and_finality():
    sources = {"retrial": (dict(id="fixture", day="2019-01-01", hash="bound"),)}
    a = "유죄판결이 확정되었다. "
    b = "특별사면으로 그 판결의 형 선고의 효력이 상실되었다."
    claim = "그 판결은 재심청구의 대상이 될 수 있다."

    def run(ctx):
        return list(opinions(Scene(claim, ctx), sources, "2020-01-01", ""))

    assert len(run(a + b)[0]["steps"]) == 2
    for ctx in (
        a,
        b,
        a + b.replace("특별", "일반"),
        a + b.replace("상실되었다", "상실되지 않았다"),
    ):
        assert not run(ctx)


def test_restore_task_without_sibling_inference():
    from law_rag.reasoning.trial268_review import assignment, render
    from law_rag.reasoning.exam_composite import Split

    s = Split("context", tuple("ABCD"), tuple("abcd"))
    layout, goal = assignment("甲에 대한 공소사실에 관하여 공소장변경이 허용되는 것은?", s)
    assert goal and assignment("그 밖의 것은?", s) == (s, "")
    checks = [
        dict(
            label=k,
            state="TRUE" if v else "FALSE",
            proofs=[dict(truth=v, ids=["s"], hashes=["h"], trace=[dict(id="s")])],
        )
        for k, v in zip("ABCD", [False, True, False, False])
    ]
    assert render(layout, checks) == 2
    assert render(layout, [*checks[:-1], dict(checks[-1], state="UNKNOWN")]) is None


def test_held_claim_stays_held_without_matching_clearance():
    from law_rag.reasoning.trial268_review import bind_check

    c = dict(review=True, state="UNKNOWN", proofs=[], blocked=["change_review"])
    assert bind_check(c, [dict(method="review_joinder")]) == c
    assert bind_check(dict(c, blocked=["change_review", "other"]), [dict(method="review_retrial")])[
        "review"
    ]
