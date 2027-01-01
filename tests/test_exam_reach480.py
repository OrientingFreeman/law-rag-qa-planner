from copy import deepcopy
from dataclasses import replace

import pytest
from test_exam_effect438 import fixture, case, DAY, THEN
from law_rag.reasoning import reach480_index as engine, reach480_sources as sources
from law_rag.reasoning.reach480_index import read, Reader, prove, digest
from law_rag.reasoning.reach480_order import holding, order
from law_rag.reasoning.reach480_dismissal import ROUTE, REJECT, dismissal
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.gap390_retrieve import Hit
from tools import run_reach480 as run, score_reach480 as grade, gaps_reach480 as gaps

UNIT = "포괄일죄의 관계에 있는 범행의 일부에 대하여 약식명령이 확정된 경우, 그 약식명령의 발령시를 기준으로 하여 그 이전의 범행에 대하여는 면소의 판결을 하고 그 이후의 범행에 대하여서만 일개의 범죄로 처벌해야 한다."
TIME = "항소이유서 미제출을 이유로 항소법원이 항소기각결정을 하여 피고인이 즉시항고하였으나 대법원이 즉시항고를 기각한 경우 기판력의 기준시점은 항소기각결정시이다."
ROUTE_QUERY = (
    "항소이유서 미제출을 이유로 한 항소기각결정에 대하여는 즉시항고를 할 수 있다."
)
PART = "경합범으로 동시에 기소된 사건에서 선고된 일부유죄, 일부무죄의 제1심판결에 대하여 검사만이 무죄부분에 대하여 항소한 경우 항소심에서 이를 파기할 때에는 유죄로 확정된 부분까지 다시 심리하여 위 무죄부분과 함께 형을 선고해야 한다."
COMP = "피고인은 유죄판결에 대하여 상소를 제기하지 아니하고 배상명령에 대하여만 독립적으로 상소를 제기하는 것은 허용된다."
LATER = "배상명령에 대한 즉시항고 제기 후 상소권자의 적법한 상소가 있는 경우 즉시항고는 취하된 것으로 본다."
TRANSFER = "유죄판결에 대한 상소가 제기된 경우에는 배상명령은 피고사건과 함께 상소심으로 이심된다."


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    assert len(run.ARMS) == len(set(run.ARMS)) == 28
    out = tmp_path / "reach480"
    out.mkdir()
    run.persist(out / "lock480", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


@pytest.mark.parametrize(
    "s",
    [
        UNIT.replace("포괄일죄", "경합범"),
        UNIT.replace("확정된", "발령된"),
        UNIT.replace("이후", "이전"),
        TIME.replace("즉시항고를", "상고를"),
        TIME.replace("기각한", "인용한"),
        TIME.replace("항소기각결정을", "항소기각판결을"),
        PART.replace("검사만이", "피고인도"),
        PART.replace("유죄로 확정된", "유죄로 판단된"),
        COMP.replace("피고인은", "피해자는"),
        COMP.replace("독립적으로 상소", "독립적으로 상고"),
        COMP.replace("배상명령", "배상신청각하"),
        LATER.replace("적법한", "부적법한"),
        TRANSFER.replace("유죄판결", "무죄판결"),
        "다만, " + UNIT,
        "원칙적으로 " + TIME,
    ],
)
def test_guard_changes(s):
    assert not read(s)


def test_order_retains_all_three_effects():
    f = read(UNIT)
    assert [(x.action, x.value) for x in f.effects] == [
        ("boundary", "발령시"),
        ("before", "면소"),
        ("after", "single"),
    ]
    changed = read(UNIT.replace("발령시", "확정시"))
    assert changed.stamp != f.stamp
    for x in changed.effects[1:]:
        assert order(fixture().idx, [], x) == ("different_boundary", None, ())
    assert order(fixture().idx, [], f.effects[0])[1] is None
    assert read(UNIT.replace("일개의", "수개의")).effects[-1].value == "multiple"


@pytest.mark.parametrize("raw", [UNIT, PART])
def test_no_short_circuit_or_swapped_support(monkeypatch, raw):
    idx = fixture().idx
    q = Query(raw, DAY)
    f = read(raw)
    log = []

    def checks(idx, x, hits, generic):
        log.append(x)
        if x == f.effects[-1]:
            return [("missing", None, ())]
        return [
            ("bound", False, ({"id": "mock", "day": DAY, "hash": digest(x.action)},))
        ]

    monkeypatch.setattr(engine, "support", checks)
    state, _, rows, p = Reader(idx).evaluate(q)
    assert state == "partial" and not p and log == list(f.effects)
    with pytest.raises(ValueError):
        prove(idx, q, f, rows[::-1])
    assert not Reader(idx, True).evaluate(q)[-1]


def test_filing_label_never_grants_permission():
    idx = fixture(extra=ROUTE).idx
    reader = Reader(idx, True)
    assert reader.evaluate(Query(ROUTE_QUERY, DAY))[-1]["truth"]
    assert (
        reader.evaluate(Query(ROUTE_QUERY.replace("즉시항고", "상고"), DAY))[-1][
            "truth"
        ]
        is False
    )
    a, b = (read(t).effects[0] for t in (TIME, TIME.replace("즉시항고", "상고")))
    assert a.basis != b.basis and a.value == b.value
    assert dismissal(idx, [], b)[1] is None
    assert dismissal(idx, [], replace(a, basis=("즉시항고", "파기")))[1] is None
    assert not Reader(fixture(extra=ROUTE, flag="cpa.361-4.1").idx).evaluate(
        Query(ROUTE_QUERY, DAY)
    )[-1]


@pytest.mark.parametrize(
    "s,wrong",
    [
        (COMP, COMP.replace("허용된다", "허용되지 않는다")),
        (LATER, LATER.replace("취하된 것으로 본다", "효력을 유지한다")),
        (TRANSFER, TRANSFER.replace("이심된다", "이심되지 않는다")),
    ],
)
def test_special_act(s, wrong):
    idx = fixture(extra=sources.DECISION).idx
    for text, sign in ((s, True), (wrong, False)):
        q = Query(text, DAY)
        state, f, rows, p = Reader(idx, True).evaluate(q)
        assert state == "proved" and p["truth"] is sign
        validate(q, p)
        row = dict(
            review=False, state="TRUE" if sign else "FALSE", stop="proved", proofs=[p]
        )
        assert sum(gaps.signed_leaves(q, f, row).values()) == 1
        copied = deepcopy(row)
        copied["proofs"][0]["trace"][0]["rule"] = "changed"
        with pytest.raises(ValueError):
            gaps.signed_leaves(q, f, copied)
        with pytest.raises(ValueError):
            prove(idx, replace(q, hold="review"), f, rows)


def test_edition_and_scope():
    q = Query(COMP, DAY)
    assert not Reader(fixture().idx).evaluate(q)[-1]
    idx = fixture(extra=sources.DECISION).idx
    for field in ("goal", "context", "topic", "hold"):
        assert not Reader(idx).evaluate(replace(q, **{field: "x"}))[-1]
    with pytest.raises(ValueError):
        Reader(idx).evaluate(replace(q, day=THEN))
    for day in (THEN, "2021-01-01"):
        idx.book.day = day
        assert Reader(idx).evaluate(replace(q, day=day))[0] == "outside_edition"


def test_partial_statute_and_inseparability():
    q = Query("상소는 재판의 일부에 대하여 할 수 있다.", DAY)
    assert Reader(fixture(extra=sources.PART).idx, True).evaluate(q)[-1]["truth"]
    assert not Reader(fixture(extra=sources.PART, omit="cpa.342.2").idx).evaluate(q)[-1]
    assert [x.action for x in read(PART).effects] == ["review", "sentence"]
    assert not Reader(fixture(extra=sources.PART).idx).evaluate(Query(PART, DAY))[-1]


def test_numbered_holding_requires_consistent_reasons_and_articles():
    doc = case("판단의 근거를 확인하였다", issue="절차의 범위")
    idx = fixture(doc).idx
    x = read(UNIT).effects[0]
    h = Hit("p0", "issue", 0, digest(doc["issue"]), 1, False)

    def fetch(hit=h, pin=None):
        return holding(
            idx,
            hit,
            x,
            pin or digest(doc),
            0,
            {0: ("근거를확인",)},
            "절차의범위",
            "판단의근거",
        )

    orig = digest(doc)
    u, *refs = fetch()
    assert refs and u["document"] == orig and u["action"] == "boundary"
    assert u["hash"] == digest(doc["body"][slice(*u["span"])])
    assert not fetch(replace(h, number=2))
    with pytest.raises(ValueError):
        fetch(replace(h, stamp="bad"))
    idx.book.tl.held.add(doc["ref"])
    assert not fetch()
    idx.book.tl.held.clear()
    doc["body"] += " 다만, 예외를 둔다."
    assert not fetch(pin=orig) and not fetch()
    doc["body"] = case("판단의 근거를 확인하였다")["body"]
    doc["articles"] = "미확인법 제10조"
    assert not fetch()


def test_unreversed_order_keeps_actual_label_and_depends_on_rejection(monkeypatch):
    from law_rag.reasoning import reach480_dismissal as module

    def support(idx, h, x, *args):
        return (
            dict(
                id=h.key,
                day=THEN,
                ref="93도836",
                hash="sample",
                document="fixture",
                basis=x.basis,
                action=x.action,
            ),
        )

    monkeypatch.setattr(module, "holding", support)
    for label in ("상고", "즉시항고"):
        x = read(TIME.replace("즉시항고", label)).effects[0]
        doc = case("예시", ref="93도836")
        h = Hit("p0", "issue", 0, digest(doc["issue"]), 1, False)
        laws = {**ROUTE, **REJECT[label]}
        idx = fixture(doc, extra=laws).idx
        _, sign, refs = dismissal(idx, [h], x)
        assert sign and refs[0]["scope"] == "time_only"
        assert refs[0]["attempt"] == label and refs[0]["authorized"] == "즉시항고"
        assert dismissal(idx, [h], replace(x, value="대법원기각시"))[1] is False
        for key in REJECT[label]:
            altered = fixture(doc, extra=laws, change=key).idx
            assert dismissal(altered, [h], x)[1] is None


def test_independent_replay_anchor():
    with pytest.raises(ValueError, match="different original"):
        gaps.analyze([], {}, {"prior": "changed"}, {})
    with pytest.raises(ValueError, match="different prior"):
        gaps.analyze([], {"prior": "changed"}, {"prior": digest({})}, {})
    before = [
        dict(claim="a", group=0, pending=True),
        dict(claim="b", group=0, pending=True),
    ]
    after = [dict(x, pending=False) for x in before]
    assert gaps.transitions(before, after, 1) == {"2->0": 1}
    with pytest.raises(ValueError):
        gaps.transitions(before, after[::-1], 1)
