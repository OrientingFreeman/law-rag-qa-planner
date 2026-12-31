"""329–334. Synthetic controls with no answer sheet, exam or network dependency."""

from dataclasses import replace
import pytest
from tools import run_link334 as run, score_link334 as score
from law_rag.reasoning.link334_audit import diagnose, summarize
from law_rag.reasoning.link334_index import Index, Query, controls
from law_rag.reasoning.link334_court import surface
from law_rag.reasoning.integrated274_routes import plan
from law_rag.reasoning.meaning_norm import proof
from law_rag.reasoning.exam_live import digest

DAY = "2020-04-01"
RULE = "검사는 문서를 받은 때에는 변호인에게 다음 자료의 열람을 요구할 수 있다."
LST = RULE + " 1. 법원이 송부한 자료 2. 담당자가 수집한 자료"
MEMBER = RULE.replace("다음 자료", "법원이 송부한 자료")
TARGET = "법원은 결정으로 감정위원을 지정하여 심리절차에 참여하게 할 수 있다."
REQUEST = "검사와 피고인이 합의하여 "
MAIN = (
    "법원은 "
    + REQUEST
    + "제5조의3제2항의 결정을 철회할 것을 신청한 때에는 그 결정을 철회하여야 한다."
)
DECISION = (
    REQUEST
    + "감정위원의 심리절차 참여결정을 철회할 것을 신청한 때에는 법원은 그 결정을 철회하여야 한다."
)
PRINCIPLE = "서류가 없으면 검사는 청구할 수 없고, 법원은 대상을 심사하여야 한다."
SUMMARY = PRINCIPLE.replace("없고", "없는 것이고").replace(
    "심사하여야", "심사를 하여야"
)
BODY = "그러나 " + SUMMARY.replace(
    "한다.", "하는 것인바, 원심의 조치는 수긍하기 어렵다."
)


def make(
    *,
    raw=LST,
    caution=False,
    target=TARGET,
    title="감정위원의 참여",
    reverse=False,
    **changes,
):
    doc = dict(
        ref="2015도100",
        day="2015-03-02",
        kind="판결",
        body="【이 유】\n" + BODY,
        articles="형사소송법 제3조",
        issue="",
        summary=SUMMARY,
        refs="",
    )
    doc.update(changes)
    rows = {
        "cpa.3.0": dict(text="서류를 보존한다.", title="가상"),
        "cpa.4.1": dict(text=raw, items=True, title="자료"),
        "cpa.5-3.2": dict(text=target, caution=caution, title=title),
        "cpa.6.2": dict(text=MAIN, title="철회"),
    }
    book = run.core.Book(
        run.core.Timeline({"p10000": doc}, DAY, [], {}),
        [dict(id="a", day="2010-01-01", rows=rows)],
    )
    source = run.Index(book, reverse=reverse)
    linked = run.Linked(source, run.Aligned(source), {})
    return Index(linked, linked, {}, source.graph, reverse)


def match(idx, raw, **fields):
    return idx.match(Query(raw, DAY, **fields))


@pytest.mark.parametrize(
    "hits,expected",
    [
        ((), "retrieval_miss"),
        (("p100",), "partial"),
        (("p100", "cpa.3.2"), "all_retrieved"),
    ],
)
def test_diagnose(hits, expected):
    row = dict(claim="a", unresolved=True, detail="mode", reach="whole_miss")
    check = dict(claim="a", proofs=[dict(ids=["p100.2#0", "cpa.3.2", "p100@100"])])
    result = diagnose(row, check, {"p100", "cpa.3.2"}, hits)
    assert result["state"] == expected and result["targets"] == 2
    assert summarize([dict(audit=result)])["hit_at"]["12"] == int(bool(hits))
    assert diagnose(row, check, set(), ())["state"] == "outside_catalog"
    assert diagnose(row, dict(check, proofs=[]), set(), ())["state"] == "no_comparator"
    assert diagnose(dict(row, unresolved=False), check, set(), ()) is None
    with pytest.raises(ValueError):
        diagnose(row, dict(check, claim="b"), set(), ())


@pytest.mark.parametrize(
    "raw,kind",
    [
        (MEMBER, "numbered_object"),
        (DECISION, "decision_reference"),
        (PRINCIPLE, "paired_passage"),
    ],
)
def test_trace(raw, kind):
    a, b = make(), make(reverse=True)
    q = Query(raw, DAY)
    paths = match(a, raw)
    assert len(paths) == 1 and paths[0]["method"] == kind
    assert (
        paths == match(b, raw) and a.manifest == b.manifest and a.find(q) == b.find(q)
    )
    assert paths[0]["truth"] and paths[0]["request"] == q.key
    assert len(controls(a, q, paths)) == 3
    assert not match(a, raw, context="별도 사실")
    assert not match(a, raw, goal="공판")
    assert not match(a, raw, hold="미상")
    assert not match(a, raw, topic="보류")
    with pytest.raises(ValueError):
        a.match(replace(q, day="2016-02-01"))
    with pytest.raises(ValueError):
        a.find(replace(q, text=" "))


@pytest.mark.parametrize(
    "bad",
    [
        LST.replace("2.", "3."),
        LST.replace("2.", "1."),
        LST.replace("다음", "다음 중"),
        LST.replace("다음", "모두 다음"),
        LST + " 다만, 일정한 경우에는 제외한다.",
        LST.replace("1.", ""),
        LST.replace("받은", "거부한"),
    ],
)
def test_no_list_shortcuts(bad):
    assert not match(make(raw=bad), MEMBER)


@pytest.mark.parametrize(
    "altered",
    [
        MEMBER.replace("문서를 받은 때에는", ""),
        MEMBER.replace("검사는", "피고인은"),
        MEMBER.replace("송부", "취득"),
        MEMBER.replace("할 수 있다", "하여야 한다"),
        MEMBER.replace("있다", "없다"),
        DECISION.replace("철회할", "취소할"),
        DECISION.replace("합의하여", ""),
        DECISION.replace("감정위원", "감독위원"),
        PRINCIPLE.replace("없으면", "있으면"),
        PRINCIPLE.split(",")[1],
        PRINCIPLE.replace("없고", "있고"),
        "다만 " + PRINCIPLE,
    ],
)
def test_no_guessing(altered):
    assert not match(make(), altered)


@pytest.mark.parametrize(
    "opts",
    [
        {"caution": True},
        {"title": "다른 대상"},
        {"target": TARGET + " 다만, 기한이 있다."},
        {"target": TARGET.replace("법원은", "검사는")},
    ],
)
def test_reference_needs_both_paragraphs(opts):
    assert not match(make(**opts), DECISION)


@pytest.mark.parametrize(
    "opts",
    [
        {"summary": ""},
        {"articles": "형사소송법 제900조"},
        {"body": "【이 유】\n" + BODY + "\n" + BODY},
        {"body": "【이 유】\n" + BODY + " 다만, 신청이 있으면 예외이다."},
        {"summary": SUMMARY.replace("없으면", "있으면")},
        {"body": "【이 유】\n" + BODY.replace("없으면", "있으면")},
    ],
)
def test_no_summary_only(opts):
    assert not match(make(**opts), PRINCIPLE)


def test_no_rewrite_in_quote():
    a = surface("‘서류가 없으면 할 수 없는 것이고, 심사한다’라는 의견이 있다.")
    b = surface("‘서류가 없으면 할 수 없고, 심사한다’라는 의견이 있다.")
    assert a and b and a != b


def test_veto_and_conflict():
    idx = make()
    q = Query(MEMBER, DAY)
    primary = dict(paths={"primary": [], "application": []}, stop="", detail={})
    routes = plan(q)
    extra = dict(
        paths={k: [] for k in routes if k not in primary["paths"]},
        detail=dict(routes=routes, blocked=[]),
    )
    app = run.SyntaxEngine(idx, run.MASK)
    assert app.decide(q, primary, extra)[0]["state"] == "TRUE"
    extra["detail"]["blocked"] = ["authority"]
    assert app.decide(q, primary, extra)[0]["state"] == "UNKNOWN"
    extra["detail"]["blocked"] = []
    primary["paths"]["primary"] = [
        proof(
            q.text,
            "whole_paragraph",
            False,
            [dict(day=DAY, id="a", hash=digest("other"))],
        )
    ]
    assert app.decide(q, primary, extra)[0]["state"] == "CONFLICT"


def test_no_key_before_registration(tmp_path, monkeypatch):
    lock = tmp_path / "fake"
    lock.write_text('{"version":328}')
    (tmp_path / "lock334").write_text("{}")
    monkeypatch.setattr(score, "LOCK", lock)
    monkeypatch.setattr(score, "key_marks", lambda *_: pytest.fail("opened key"))
    with pytest.raises(ValueError, match="unregistered"):
        score.score(tmp_path, tmp_path, tmp_path)
