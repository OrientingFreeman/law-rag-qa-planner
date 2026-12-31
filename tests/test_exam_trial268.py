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


def test_authored_scenarios_with_scoped_rules():
    from types import SimpleNamespace
    from law_rag.reasoning.ground262_cases import Rule
    from law_rag.reasoning.trial268_review import Review
    from tools.probe268 import scenarios

    refs = (dict(id="demo", day="2019-01-01", hash="bound"),)
    rows = [
        Rule(
            "item",
            "demo",
            (f"피고인이{event}때에는", "변호인이없는때에는"),
            "법원은직권으로변호인을선정하여야한다",
            refs,
        )
        for event in ("구속된", "미성년자인", "70세이상인")
    ]
    rows.append(
        Rule(
            "statute", "demo", ("일몰전에검증에착수한때에는",), "일몰후라도검증을계속할수있다", refs
        )
    )
    graph = SimpleNamespace(
        day="2020-01-01", rules=dict(enumerate(rows)), blocked=set(), validate=rows.__getitem__
    )
    book = SimpleNamespace(day=graph.day, tl=SimpleNamespace(docs={}), current={"rows": {}})
    engine = Review(book, graph)
    engine.sources = {"retrial": refs}
    for _, text, ctx, want in scenarios():
        paths, log = engine.review(text, ctx)
        assert (paths[0]["truth"] if paths else None) is want, (text, ctx, log)
    assert not engine.review("해당한다.", "甲은 증인이다. 乙은 증인이다.")[0]


def test_unknown_clause_never_contributes():
    from law_rag.reasoning.trial268_review import children

    assert children("그는‘있고,없다’고썼다") is None
    assert children("가능하다.또는의무가있다") == ("or", "가능하다", "의무가있다")


def test_unsupported_control_cannot_silently_pass():
    from tools.score_trial268 import controls

    with pytest.raises(ValueError):
        controls({})


def test_changed_registration_blocks_grading(tmp_path, monkeypatch):
    from tools import score_trial268 as s

    monkeypatch.setattr(s, "LOCK", tmp_path / "registered")
    s.persist(s.LOCK, dict(version=268))
    s.persist(tmp_path / "lock268", dict(version=267))
    monkeypatch.setattr(s, "key_marks", lambda *args: pytest.fail("read keys"))
    with pytest.raises(ValueError, match="unregistered"):
        s.score(tmp_path, tmp_path)


def test_order_and_reversal_controls():
    from tools.run_trial268 import audit_permutation
    from law_rag.reasoning.exam_composite import Split

    layout = Split(
        "single",
        tuple("ABCD"),
        tuple("abcd"),
        tuple(tuple(i == j for i in range(4)) for j in range(4)),
    )
    checks = [
        dict(
            label=k,
            state="TRUE" if v else "FALSE",
            proofs=[dict(truth=v, ids=["s"], hashes=["h"], trace=[dict(id="s")])],
        )
        for k, v in zip("ABCD", [False, True, False, False])
    ]
    assert audit_permutation(layout, checks, 2)
    with pytest.raises(ValueError):
        audit_permutation(layout, checks, 3)


def test_scope_requires_matching_article_and_whole_quote():
    from law_rag.reasoning.trial268_chain import opinions

    refs = (dict(id="fixture", day="2019-01-01", hash="bound"),)

    def check(s):
        return list(opinions(Scene(s), {"joinder": refs}, "2020-01-01", "가상조문"))

    s = "형사소송법 제364조의2(가상조문)의 규정은 공동피고인 사이에서 파기의 이유가 공통되는 해당 범죄사실이 동일한 소송절차에서 병합심리된 경우에만 적용된다."
    assert check(s)[0]["truth"]
    assert not check(s.replace("가상조문", "다른조문"))
    assert not check(s.replace("경우에만", "경우에는"))
    assert not check(s.replace("동일한", "다른"))
    assert not check(s.replace("364", "365"))


def test_registered_audit():
    from tools.run_trial268 import LOCK, DATA, code, read, digest, base, STAGES

    lock = read(LOCK)
    report = read(DATA / "exam_trial268_scores.json")
    assert lock["code"] == code() and lock["baseline"] == digest(read(base.LOCK))
    assert lock["role"] == "development" and set(lock["predictions"]) == {"2019", "2020"}
    assert report["lock"] == digest(lock)
    assert report["overall"]["262"] == read(DATA / "exam_ground262_scores.json")["overall"]["262"]
    assert set(report["overall"]) == set(STAGES)
    for y, d in report["diagnostics"].items():
        before = report["years"][y]["262"]
        assert before["claims"] == sum(d["cold"].values()) == d["standalone"]
        assert before["claims"] - before["confirmed"] == sum(d["from_unresolved"].values())
        for row in report["years"][y].values():
            assert row["claims"] == before["claims"]
            assert row["answered"] == row["unresolved_per_question"].get("0", 0)
    tr = report["transitions"]
    assert tr["262-268"]["lost"] == tr["262-268"]["reversed"] == 0
    assert sum(report["missing_from_independent"].values()) == tr["268-independent"]["lost"]
    counts = report["controls"]["all"]
    assert counts["count"] == counts["safe"] + counts["correct"]
