from dataclasses import replace
import pytest
from test_exam_effect438 import fixture, case, DAY, THEN
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.bind474_index import Reader, read, prove, digest
from law_rag.reasoning.bind474_agency import context, GRANT
from law_rag.reasoning.bind474_sources import concurrence
from law_rag.reasoning.bind474_burden import absence
from tools import run_bind474 as run, score_bind474 as grade, gaps_bind474 as gaps

ABSENT = "피고인이 알리바이를 주장하는 경우에는 이에 관한 입증책임은 검사에게 있다."
CHARGE = "공소된 범죄사실에 대한 증명책임은 검사에게 있다."
BLANKET = "형사소송법에 대리에 관한 명문의 규정이 없어도 소송행위의 대리는 허용된다."
BANK = "동일인 대출한도 초과대출 행위로 인하여 상호저축은행에 손해를 가함으로써 상호저축은행법 위반죄와 업무상배임죄가 모두 성립한 경우, 양 죄는 상상적 경합관계에 있으므로 그 중 1죄에 대한 확정판결의 기판력은 다른 죄에 대하여도 미치지 않는다."
FACTS = {
    "cpa.254.4": "공소사실의 기재는 범죄의 시일, 장소와 방법을 명시하여 사실을 특정할 수 있도록 하여야 한다.",
    "cpa.307.2": "범죄사실의 인정은 합리적인 의심이 없는 정도의 증명에 이르러야 한다.",
}


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    assert len(run.ARMS) == len(set(run.ARMS)) == 26
    out = tmp_path / "bind474"
    out.mkdir()
    run.persist(out / "lock474", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


@pytest.mark.parametrize(
    "s",
    [
        ABSENT.replace("입증책임", "증거제출책임"),
        ABSENT.replace("피고인", "증인"),
        "소수설에 따르면 " + ABSENT,
        CHARGE.replace("공소된", "별개의"),
        BLANKET.replace("허용된다", "허용되지 않는다"),
        "고발취소의 대리는 허용된다.",
        BANK.replace("모두 성립", "하나만 성립"),
        BANK.replace("상상적", "실체적"),
    ],
)
def test_no_scope_expansion(s):
    assert read(s) is None


def test_delegation_without_counterexample():
    idx = fixture(extra=GRANT).idx
    reader = Reader(idx)
    for s in [BLANKET, "고발의 대리는 허용된다.", "고발의 대리는 허용되지 않는다."]:
        assert not reader.evaluate(Query(s, DAY))[-1]
    assert not context(idx, THEN)
    q = Query("고소취소의 대리는 허용되지 않는다.", DAY)
    state, f, rows, p = reader.evaluate(q)
    assert state == "proved" and p["truth"] is False
    validate(q, p)
    with pytest.raises(ValueError):
        prove(idx, q, f, [("bound", True, *rows[0][2:])])
    with pytest.raises(ValueError):
        prove(idx, replace(q, context="다른 사건"), f, rows)
    with pytest.raises(ValueError):
        reader.evaluate(replace(q, day=THEN))
    assert Reader(fixture(extra=GRANT, flag="cpa.236.0").idx).evaluate(q)[-1] is None


def test_two_dependencies_no_short_circuit(monkeypatch):
    from law_rag.reasoning import bind474_index

    idx = fixture().idx
    q = Query(BANK, DAY)
    a, b = read(BANK).effects
    assert a.action == "concurrence" and b.action == "reach" and b.value == "no"
    assert concurrence(idx, [], a)[1] is None
    seen = []

    def first_only(idx, x, hits, generic):
        seen.append(x)
        if x == a:
            return [
                ("relation", False, ({"id": "synthetic", "day": DAY, "hash": "h"},))
            ]
        return [("missing", None, ())]

    monkeypatch.setattr(bind474_index, "support", first_only)
    state, _, _, p = Reader(idx).evaluate(q)
    assert seen == [a, b] and state == "partial" and p is None


def rule():
    return case(
        "형사재판에서 공소된 범죄사실에 대한 입증책임은 검사에게 있는 것이고, 유죄의 인정은 법관으로 하여금 합리적인 의심을 할 여지가 없을 정도로 공소사실이 진실한 것이라는 확신을 가지게 하는 증명력을 가진 증거에 의하여야 하므로, 그와 같은 증거가 없다면 설령 피고인에게 유죄의 의심이 간다 하더라도 피고인의 이익으로 판단할 수밖에 없다",
        issue="형사재판에서 공소사실에 대한 입증책임의 소재",
    )


def test_interpretation_is_explicit_and_separable():
    doc = rule()
    idx = fixture(doc, extra=FACTS).idx
    q = Query(ABSENT, DAY)
    p = Reader(idx).evaluate(q)[-1]
    assert p and p["truth"] and "doctrine.alibi" in p["ids"]
    assert any(u.get("alternative") == "defense_indirect_fact" for u in p["trace"])
    assert not Reader(idx, True).evaluate(q)[-1]
    assert Reader(idx, True).evaluate(Query(CHARGE, DAY))[-1]["truth"]
    assert not Reader(idx).evaluate(
        Query(ABSENT.replace("검사에게", "피고인에게"), DAY)
    )[-1]["truth"]
    assert not absence(idx, replace(read(ABSENT).effects[0], basis=()))
    idx.book.tl.held.add(doc["ref"])
    assert Reader(idx).evaluate(q)[-1] is None


@pytest.mark.parametrize(
    "failure", ["missing", "caution", "different", "reason", "exception", "new"]
)
def test_require_matching_sources(failure):
    doc = rule()
    kw = {"extra": FACTS}
    if failure == "missing":
        kw["omit"] = "cpa.254.4"
    elif failure == "caution":
        kw["flag"] = "cpa.307.2"
    elif failure == "different":
        kw["change"] = "cpa.307.2"
    elif failure == "reason":
        doc["body"] = doc["body"].replace("검사", "피고인")
    elif failure == "exception":
        doc["body"] += " 다만, 예외가 있다."
    else:
        doc["articles"] = "미확인법 제1조"
    assert not Reader(fixture(doc, **kw).idx).evaluate(Query(ABSENT, DAY))[-1]


def test_prior_binding():
    with pytest.raises(ValueError, match="different original"):
        gaps.analyze([], {}, {"prior": "changed"}, {})
    with pytest.raises(ValueError, match="different prior"):
        gaps.analyze([], {"prior": "changed"}, {"prior": digest({})}, {})


def test_parallel_citations_and_changed_source(monkeypatch):
    from law_rag.reasoning import bind474_sources as source
    from law_rag.reasoning.gap390_retrieve import Hit

    records = []
    hits = []
    for i, (ref, (_, _, special)) in enumerate(source.BANK.items()):
        doc = case(
            "동일인대출한도초과대출행위로 상호저축은행에 손해가 생겨 "
            + source.BOTH
            + " 두 죄는 "
            + source.IDEAL
            + "다",
            issue="두 죄의 관계",
            articles="형사소송법 제364조," + special,
            ref=ref,
        )
        records.append(doc)
        hits.append(Hit(f"p{i}", "issue", 0, digest(doc["issue"]), 1, False))
        monkeypatch.setitem(source.BANK, ref, (0, digest(doc), special))
    monkeypatch.setattr(source, "PENAL", "형사소송법제364조")
    idx = fixture(*records).idx
    x = read(BANK).effects[0]
    assert concurrence(idx, hits[:1] * 2, x)[1] is None
    a = concurrence(idx, hits, x)
    assert a[1] and a == concurrence(idx, hits[::-1], x)
    idx.book.tl.held.add(records[0]["ref"])
    assert concurrence(idx, hits, x)[1] is None
    idx.book.tl.held.clear()
    records[1]["body"] += " 다만, 다른 사정이 있다."
    assert concurrence(idx, hits, x) == source.BLOCK


def test_conflicting_rule_and_cutoff():
    q = Query(CHARGE, DAY)
    a, b = rule(), rule()
    b["ref"] = "2006도2"
    for k in ("summary", "body"):
        b[k] = b[k].replace("검사에게", "피고인에게")
    state, _, _, p = Reader(fixture(a, b).idx).evaluate(q)
    assert state == "conflict" and not p
    idx = fixture(extra=FACTS).idx
    idx.book.day = "2012-06-30"
    assert not absence(idx, read(ABSENT).effects[0])


def test_changed_interpretation_invalidates_signed_trace():
    from copy import deepcopy

    idx = fixture(rule(), extra=FACTS).idx
    q = Query(ABSENT, DAY)
    _, f, _, p = Reader(idx).evaluate(q)
    row = dict(review=False, state="TRUE", stop="proved", proofs=[p])
    assert gaps.signed_leaves(q, f, row) == {"bearer.true": 1}
    altered = deepcopy(row)
    next(u for u in altered["proofs"][0]["trace"] if u["id"] == "doctrine.alibi")[
        "basis"
    ] = ("changed",)
    with pytest.raises(ValueError):
        gaps.signed_leaves(q, f, altered)
    with pytest.raises(ValueError):
        gaps.signed_leaves(q, f, dict(row, state="FALSE"))
