"""361–366. Synthetic language pairs and integrity tests. No answer keys."""

from dataclasses import replace
from types import SimpleNamespace as NS
import pytest

from tools import run_match366 as run, score_match366 as score
from tools.audit_match366 import inspect_hits
from law_rag.reasoning.match366_frame import compare
from law_rag.reasoning.match366_language import parse
from law_rag.reasoning.match366_sources import holdings, statute
from law_rag.reasoning.match366_index import derive
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.rebuttal_search import CounterSearch, Passage

DAY = "2016-04-01"
RAW = "검사, 피의자 또는 대리인은 법원에 대하여 심문기일의 변경을 신청할 수 있다. 이 경우 당해 신청에 관한 법원의 결정에 대하여는 불복할 수 없다."
CLAIM = "대리인, 검사, 피의자는 법원에 대하여 심문기일의 변경을 신청할 수 있으며, 이 신청에 관한 법원의 결정에 대하여는 불복할 수 없다."
RULE = "법원은 필요하다고 인정하는 때에는 증인을 소환할 수 있으며, 증인은 법원의 소환이 없는 때에도 심문기일에 출석할 수 있다."
EVENT = "심문기일에 법원은 필요하다고 인정하는 경우 증인을 소환할 수 있으며, 증인은 법원의 소환이 없는 때에도 출석할 수 있다."
UNIT = dict(id="cpa.10.1", day=DAY, hash=digest(RAW))
CLOCK = "항소법원이 피고인에게 소송기록 접수통지를 함에 있어 3회에 걸쳐 그 통지서를 송달한 경우, 항소이유서 제출기간의 기산일은 최초 송달의 효력이 발생한 날의 다음날부터이다."


def test_retrieve_only():
    s = CounterSearch([Passage("k", RAW, "src", "ref", DAY, "review")], DAY)
    q = Query(CLAIM, DAY)
    report = dict(
        query=digest([q.text, q.context, DAY]), candidates=1, stop="unmatched"
    )
    item = inspect_hits(s, q, report)
    assert not item["hits"][0]["eligible"] and "truth" not in item
    for changed in (dict(query="other"), dict(candidates=2)):
        with pytest.raises(ValueError):
            inspect_hits(s, q, dict(report, **changed))


@pytest.mark.parametrize("a,b", [(RAW, CLAIM), (RULE, EVENT)])
def test_all_effects(a, b):
    source = parse(a, authority=True)
    assert compare(parse(b), source) == (True, True)
    opposite = b[:-3] + ("있다." if b.endswith("없다.") else "없다.")
    assert compare(parse(opposite), source) == (True, False)
    q = Query(opposite, DAY)
    path = derive(q, parse(opposite), source, [UNIT])
    assert path["truth"] is False and len(path["derivation"]["trace"]) == 3
    validate(q, path)
    with pytest.raises(ValueError):
        validate(q, dict(path, truth=True))
    with pytest.raises(ValueError):
        validate(replace(q, text=b), path)
    with pytest.raises(ValueError):
        validate(replace(q, day="2001-01-01"), path)


@pytest.mark.parametrize(
    "old,new",
    [
        ("피의자", "피고인"),
        ("검사, ", ""),
        ("검사", "대리인"),
        ("변경", "지정"),
        ("불복", "항고"),
        ("이 신청", "다른 신청"),
        ("법원", "검사"),
    ],
)
def test_party_or_scope_change(old, new):
    assert compare(parse(CLAIM.replace(old, new)), parse(RAW, authority=True)) is None


@pytest.mark.parametrize("change", ["다만, ", "다음 날부터 ", "항상 ", "예외적으로 "])
def test_missing_qualification(change):
    assert not parse(change + EVENT)


def test_only_normalize_duty_not_permission():
    original = parse("재판장은 당사자에게 결과를 통지하여야 한다.")
    assert compare(parse("재판장은 당사자에게 결과를 통지해야 한다."), original) == (
        True,
    )
    assert compare(
        parse("재판장은 당사자에게 결과를 통지할 필요가 없다."), original
    ) == (False,)
    assert (
        compare(parse("재판장은 당사자에게 결과를 통지할 수 있다."), original) is None
    )


def test_distinct_clock_effect():
    source = parse("형사소송법 제361조의2 제1항에 따라 " + CLOCK, authority=True)
    assert compare(parse(CLOCK), source) == (True,)
    assert compare(parse(CLOCK.replace("최초", "최후")), source) == (False,)
    assert parse(CLOCK, authority=True) is None


@pytest.mark.parametrize(
    "old,new",
    [
        ("3회", "1회"),
        ("3회", "2회"),
        ("항소법원", "검사"),
        ("피고인", "변호인"),
        ("다음날", "당일"),
        ("기산일", "만료일"),
    ],
)
def test_other_clock_not_refutation(old, new):
    assert compare(parse(CLOCK.replace(old, new)), parse(CLOCK)) is None


@pytest.mark.parametrize("flag", ["caution", "transition", "items"])
def test_statute_restrictions(flag):
    b = NS(current=dict(rows={UNIT["id"]: dict(text=RAW, **{flag: True})}))
    assert not list(statute(b, UNIT["id"], parse))


def test_statute_content_must_match():
    b = NS(current=dict(rows={UNIT["id"]: dict(text=RAW)}), law=lambda *a: UNIT)
    assert len(list(statute(b, UNIT["id"], parse))) == 1
    b.current["rows"][UNIT["id"]]["text"] = RAW.replace("변경", "지정")
    assert not list(statute(b, UNIT["id"], parse))


@pytest.mark.parametrize("why", ["held", "later", "alert", "opinion"])
def test_case_blocks(why):
    d = dict(
        ref="r",
        day="2020-01-01" if why == "later" else DAY,
        summary="반대의견" if why == "opinion" else "",
        issue="",
    )
    tl = NS(docs={"p1": d}, held={"r"} if why == "held" else set())
    book = NS(day=DAY, tl=tl, alerts={"p1"} if why == "alert" else set())
    idx = NS(book=book, supplement=NS(held=set()))
    assert not list(holdings(idx, "p1", parse))


def test_diagnostics():
    a = dict(
        dice=7000,
        eligible=True,
        available=True,
        matched=False,
        wide_only=False,
        parsed=False,
    )
    stats = score.diagnostics([dict(audit=a, controls=[], matches=[])])
    assert stats["counts"]["matched"] == 0 and stats["overlap"]["high"] == 1


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code()
    assert lock["prior"] == digest(run.core.read(run.old.LOCK))
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    target = tmp_path / "match366"
    target.mkdir()
    run.persist(target / "lock366", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        score.registered(tmp_path, "normal")


def synthetic_index():
    raw = "형사소송법 제361조의2 제1항에 따라 " + CLOCK
    doc = dict(
        ref="2010도123",
        day="2010-05-27",
        body="【이 유】\n" + raw,
        kind="판결",
        refs="",
        summary="[1] " + raw,
        issue="[1] 항소이유서 제출기간의 기산일(=최초 송달 익일)",
        articles="[1] 형사소송법 제361조의2, 제361조의3 / [2] 형사소송법 제1조",
    )
    rows = {"cpa.361-2.1": {}, "cpa.361-3.1": {}}
    book = NS(
        day=DAY,
        current=dict(rows=rows),
        tl=NS(held=set(), docs={"p": doc}),
        alerts={},
        law=lambda k, pattern, since: dict(id="cpa." + k, hash=digest(k), day=DAY),
    )
    return NS(book=book, supplement=NS(held=set())), doc


def test_corroborate_span_and_paragraphs():
    idx, doc = synthetic_index()
    ((frame, units),) = holdings(idx, "p", parse)
    assert [u["id"] for u in units] == ["p", "cpa.361-2.1", "cpa.361-3.1"]
    start, end = units[0]["span"]
    assert digest(doc["body"][start:end]) == units[0]["hash"]
    assert compare(parse(CLOCK), frame) == (True,)


@pytest.mark.parametrize(
    "cause",
    ["summary", "issue", "article", "restriction", "history", "later", "conflict"],
)
def test_incomplete_corroboration(cause):
    idx, doc = synthetic_index()
    if cause == "summary":
        doc["summary"] = doc["summary"].replace("최초", "최후")
    if cause == "issue":
        doc["issue"] = doc["issue"].replace("최초", "최후")
    if cause == "article":
        doc["articles"] = doc["articles"].replace("제361조의3", "제4조")
    if cause == "restriction":
        doc["body"] += "\n다만, 다음의 경우에는 달리 정한다."
    if cause == "history":
        idx.book.law = lambda *a, **k: None
    if cause == "later":
        idx.supplement.held.add(doc["ref"])
    if cause == "conflict":
        doc["summary"] += " [2] " + doc["summary"][4:]
    assert not list(holdings(idx, "p", parse))


def test_temporal_segments_are_not_interchangeable():
    raw = "포괄일죄의 관계에 있는 범행 일부에 관하여 약식명령이 확정된 경우, 약식명령의 발령시를 기준으로 하여 그 전의 범행에 대하여는 면소의 판결을 하고 그 이후의 범행에 대해서만 1개의 범죄로 처벌하여야 한다."
    f = parse(raw)
    assert compare(f, f) == (True, True)
    assert compare(f, parse(raw.replace("발령시", "확정시"))) is None
    assert compare(f, parse(raw.replace("대해서만", "대해서"))) is None


def test_mask_discards_targeted_additions(monkeypatch):
    q = Query(EVENT, DAY)
    monkeypatch.setattr(
        run.old.DatedEngine, "search", lambda self, q: ([], dict(automatic="parse"))
    )
    idx = NS(
        aligned=lambda q: [
            dict(method="aligned_attendance"),
            dict(method="aligned_single"),
        ]
    )
    app = object.__new__(run.Engine)
    app.registry = idx
    app.arm = "reduced"
    assert [p["method"] for p in app.search(q)[0]] == ["aligned_single"]
    app.arm = "augmented"
    assert len(app.search(q)[0]) == 2
    monkeypatch.setattr(
        run.old.DatedEngine, "search", lambda self, q: ([], dict(automatic="disputed"))
    )
    assert not app.search(q)[0]
