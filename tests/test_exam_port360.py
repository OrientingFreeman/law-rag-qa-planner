"""355-360. Synthetic inputs only. No exam keys, inference cache or network."""

from types import SimpleNamespace as NS
import pytest

from tools import freeze_port360 as freeze, score_port360 as score, run_port360 as run
from law_rag.reasoning.port360_calendar import calendar, stamp
from law_rag.reasoning.port360_tasks import combinations
from law_rag.reasoning.port360_matrix import parse
from law_rag.reasoning.meaning_norm import proof
from law_rag.reasoning.integrated274_core import Query

DAY = "2016-07-01"
OPTIONS = ["ㄱ, ㄴ", "ㄱ, ㄷ", "ㄴ, ㄹ", "ㄷ, ㄹ"]
GROUP = " ㄱ. 문서를 작성한다. ㄴ. 통지한다. ㄷ. 이송한다. ㄹ. 보관한다."
STEM = "다음 중 옳은 것을 모두 고른 것은?"
GRID = ["○ / × / ×", "× / ○ / ×", "× / ○ / ○", "○ / ○ / ×"]
CASE = (
    "다음 중 ㉠ ~ ㉢에 대해 증거능력이 있는 것(○)과 없는 것(×)을 순서대로 바르게 나열한 것은? "
    "○ 나무에서 ㉠사진 을 발견하고 ㉡확인서 를 받았다. ○ 건물에서 ㉢장부 를 찾았다. ㉠ ㉡ ㉢"
)


def edition(day, source="s"):
    return dict(day=day, id=source, rows={"cpa.1.0": {"text": day}})


def test_cutoff_preserves_successive_dates():
    documents = [edition("2016-01-02"), edition(DAY), edition("2016-07-02")]
    modern, laws = calendar(documents, {"a": dict(documents[1], law="001671")}, DAY)
    assert len(modern) == len(laws) == 2 and modern[-1]["day"] == DAY
    assert stamp(NS(day=DAY, current=documents[1]), modern[-1])["effective"] == DAY


@pytest.mark.parametrize(
    "sequence",
    [
        [],
        [edition("2017-01-01")],
        [edition(DAY), edition(DAY, "s2")],
        [edition(DAY), dict(edition(DAY), rows={})],
    ],
)
def test_reject_missing_and_ambiguous_dates(sequence):
    with pytest.raises(ValueError):
        calendar(sequence, {}, DAY)


@pytest.mark.parametrize(
    "changed", [dict(id="x"), dict(day="2016-01-02"), dict(rows={})]
)
def test_stale_reader(changed):
    with pytest.raises(ValueError):
        stamp(NS(day=DAY, current=edition(DAY)), dict(edition(DAY), **changed))


@pytest.mark.parametrize("bad", ["ㄱ, ㄱ", "ㄱ, ㅁ", "ㄱ, ㄹ,", "ㄴ, ㄱ", "ㄱ 또는 ㄹ"])
def test_failed_group(bad):
    assert not combinations(tuple("ㄱㄴㄷㄹ"), OPTIONS[:3] + [bad], True)


@pytest.mark.parametrize("direction,first", [("옳은", True), ("옳지 않은", False)])
def test_group_polarity_and_no_option_leakage(direction, first):
    stem = STEM.replace("옳은", direction) + GROUP
    a, group = next(run.tasks([[stem, *OPTIONS]], DAY))
    b, changed = next(run.tasks([[stem, *reversed(OPTIONS)]], DAY))
    assert a.layout.patterns[0] == (first, first, not first, not first)
    assert a.layout.patterns == b.layout.patterns[::-1]
    assert group == changed
    assert all(not q.context and not q.hold for _, _, q in group)


def test_negated_membership_preserves_positive_predicate():
    row = ["중단 사유에 해당하지 않는 것을 모두 고른 것은?" + GROUP, *OPTIONS]
    task, group = next(run.tasks([row], DAY))
    assert all("중단 사유에 해당한다" in q.text for _, _, q in group)
    assert task.layout.patterns[0] == (False, False, True, True)


def test_composite_keeps_both_requirements():
    row = [
        "자유로운 증명의 대상이면서도 거증책임이 검사에게 있는 것을 모두 고른 것은?"
        + GROUP,
        *OPTIONS,
    ]
    t, group = next(run.tasks([row], DAY))
    assert t.kind == "conjunction"
    assert all(
        "자유로운 증명" in q.text and "거증책임이 검사" in q.text for _, _, q in group
    )


def test_application_question_polarity():
    row = ["자백에 대한 보강증거가 될 수 없는 것은?", "가", "나", "다", "라"]
    t, g = next(run.tasks([row], DAY))
    assert t.layout.patterns[0] == (False, True, True, True)
    assert all(q.text.endswith("보강증거가 될 수 있다.") for _, _, q in g)


def test_exhibit_bound_to_own_scene():
    a, g = next(run.tasks([[CASE, *GRID]], DAY))
    assert a.layout.claims == ("사진", "확인서", "장부")
    assert all(
        q.text.endswith("증거능력이 있다.") and "○" not in q.text and "×" not in q.text
        for _, _, q in g
    )
    assert "건물" not in g[0][2].context and "나무" not in g[2][2].context
    _, other = next(
        run.tasks([[CASE.replace("건물", "건물 안"), *reversed(GRID)]], DAY)
    )
    assert [x[2] for x in g[:2]] == [x[2] for x in other[:2]]
    assert g[2][2] != other[2][2]


@pytest.mark.parametrize("bad", ["㉠사진", "㉡확인서", "㉢장부"])
def test_missing_exhibits(bad):
    with pytest.raises(ValueError):
        parse([CASE.replace(bad, "자료"), *GRID])


@pytest.mark.parametrize("bad", ["○ / ×", "○ / ? / ×", GRID[0]])
def test_bad_matrix(bad):
    with pytest.raises(ValueError):
        parse([CASE, *GRID[:3], bad])


@pytest.mark.parametrize("method", ["order_and_withdrawal", "opportunity_and_effect"])
def test_exclude_specialized_only_after_binding_check(method):
    q = Query("예시", DAY)
    path = proof(
        q.text, method, True, [dict(id="cpa.1.0", day=DAY, hash="x")], request=q.key
    )
    app = object.__new__(freeze.DatedEngine)
    app.excluded = ()
    assert app.keep(q, [path]) == [path]
    app.excluded = freeze.span.MASK
    assert not app.keep(q, [path])
    with pytest.raises(ValueError):
        app.keep(q, [dict(path, request="other")])
    with pytest.raises(ValueError):
        app.keep(q, [dict(path, method="unrecognized")])


def test_no_partial_answer():
    task, group = next(run.tasks([[STEM + GROUP, *OPTIONS]], DAY))
    checks = []
    for i, (label, key, q) in enumerate(group):
        path = proof(q.text, "test", i < 2, [dict(id="cpa.1.0", day=DAY, hash="x")])
        checks.append(
            dict(
                label=label,
                claim=key,
                state="TRUE" if i < 2 else "FALSE",
                proofs=[path],
            )
        )
    assert run.base.project(task.layout, checks) == 1
    for i in range(4):
        missing = checks.copy()
        missing[i] = dict(checks[i], state="UNKNOWN", proofs=[])
        assert run.base.project(task.layout, missing) is None


def test_registered(tmp_path):
    lock = run.core.read(freeze.LOCK)
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    assert lock["code"] == freeze.code() and lock["role"] == "diagnostic"
    run.persist(tmp_path / "lock360", dict(lock, role="unseen"))
    with pytest.raises(ValueError, match="unregistered"):
        score.registered(tmp_path)


def test_paths_separate_search_from_proofs():
    from tools.report_dated_paths import breakdown

    replay = dict(
        year=2014,
        paper="p",
        edition={},
        records={"full": [dict(kind="statement", checks=[dict(query="test")])]},
    )
    item = dict(
        primary=dict(
            detail=dict(initial=dict(stop="unmatched", candidates=3)),
            paths=dict(primary=[]),
        ),
        extra=dict(paths={}),
    )
    packet = dict(
        certificates=run.PINS[2014],
        code=run.code(),
        paper="p",
        info={},
        answers=dict(test=item),
    )
    result = breakdown(replay, packet)
    assert result["with_candidates"] == 1 and not result["nonempty_paths"]
    assert result["initial"] == {"unmatched": 1}
    with pytest.raises(ValueError):
        breakdown(replay, dict(packet, answers={}))


def test_refuse_copy_as_reverse(tmp_path):
    run.persist(tmp_path / "port2014", dict(year=2014))
    with pytest.raises(ValueError, match="different replay"):
        freeze.register(tmp_path, tmp_path)


@pytest.mark.parametrize(
    "direction,first", [("허용되는", True), ("허용되지 않는", False)]
)
def test_goal_layout_applies_after_independent_decisions(direction, first):
    row = [
        f"공소사실에 관하여 공소장 변경이 {direction} 것은?",
        "가의 경우",
        "나의 경우",
        "다의 경우",
        "라의 경우",
    ]
    before, original = next(run.tasks([row], DAY))
    task, group = next(freeze.projection_groups([row], DAY))
    assert original == group and all(
        q.goal == "공소장변경이 허용된다" for _, _, q in group
    )
    assert not before.layout.patterns
    checks = []
    for i, (label, key, q) in enumerate(group):
        sign = (i == 2) == first
        path = proof(q.text, "test", sign, [dict(id="synthetic", day=DAY, hash="x")])
        checks.append(
            dict(
                label=label, claim=key, state="TRUE" if sign else "FALSE", proofs=[path]
            )
        )
    assert run.base.project(task.layout, checks) == 3
    checks[0].update(state="UNKNOWN", proofs=[])
    assert run.base.project(task.layout, checks) is None
