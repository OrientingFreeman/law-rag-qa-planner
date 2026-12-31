"""Offline synthetic controls for semantic alignment. No local court or exam data."""

from dataclasses import replace
import pytest

from law_rag.reasoning.align304_sections import restore, references_for

from law_rag.reasoning.align304_context import groups
from law_rag.reasoning.align304_logic import compare, proposition
from law_rag.reasoning.align304_apply import Aligned, claim
from law_rag.reasoning.auto298_apply import Index, Automatic
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_routes import plan
from law_rag.reasoning.meaning_norm import proof
from tools.run_align304 import core
from tools.probes_align304 import challenges, extra_prompts, body_sign
from tools.score_align304 import diagnostics, validate

DAY = "2020-09-26"
S = "검사는 가상신청증빙문서를 작성할 수 있다."
T = "법원은 가상의 신청증빙서면을 접수할 수 있다."
NEG = S.replace("수 있다", "수 없다")
DUTY = S.replace("할 수 있다", "해야 한다")
LIMIT = "다만 특수한 경우에는 그러하지 아니하다."
PAIR = S + " " + LIMIT


def document(s=S, **kwargs):
    doc = dict(
        body="【이 유】\n" + s,
        summary=s,
        issue="가상 문서를 작성할 수 있는지 여부(적극)",
        articles="형사소송법 제100조 제1항",
        kind="판결",
        day="2015-01-01",
        ref="2015도100",
        refs="",
    )
    doc.update(kwargs)
    return doc


def index(doc=None, other=None, warning=None, reverse=False):
    docs = {"p10000": doc or document()}
    if other:
        docs["p10001"] = other
    timeline = core.Timeline(docs, DAY, [], warning or {})
    version = dict(
        day="2012-01-01",
        id="edition",
        rows={"cpa.100.1": dict(text="가상 규정", caution=False)},
    )
    return Aligned(
        Index(core.Book(timeline, [version]), reverse=reverse), reverse=reverse
    )


@pytest.mark.parametrize(
    "a,b", [("가.", "나."), ("[ 1 ]", "［2］"), ("1.", "2."), ("1)", "2)")]
)
def test_layout(a, b):
    text = f"【판결요지】\n{a} {S}\n{b} {T}"
    items = restore(text).items
    assert [text[i.start : i.end] for i in items] == [S, T]
    assert references_for(text, 2) == T
    assert not references_for(text, 3)


@pytest.mark.parametrize(
    "text",
    [
        "[1] 문장 [3] 후속",
        "[1] 문장 [1] 반복",
        "가. 갑 [2] 을",
        "[1] [2] 항목",
        "[1 불완전",
        "앞부분 [1] 문장",
    ],
)
def test_bad_numbering(text):
    assert not restore(text).items and restore(text).state != "missing"


def test_exception_link():
    (item,) = restore(PAIR).items
    ((a, b),) = groups(item)
    assert b.link == "explicit_exception"
    assert item.raw[a.start : a.end].endswith("있다")
    assert claim(PAIR).tail
    assert compare(claim(PAIR), claim(S)) == "conditional"
    assert not claim(S + " " + T)


@pytest.mark.parametrize(
    "a,b",
    [
        (S, "가상신청증빙문서는 검사에 의하여 작성될 수 있다."),
        (S, S.replace("검사는", "검사가")),
        (DUTY, S.replace("할 수 있다", "할 의무가 있다")),
        (DUTY, S.replace("할 수 있다", "하지 않으면 안 된다")),
        (
            S.replace("할 수 있다", "할 필요가 있다"),
            S.replace("할 수 있다", "하는 것이 필요하다"),
        ),
        (NEG, NEG.replace("할 수 없다", "할 수는 없다")),
    ],
)
def test_equivalence(a, b):
    assert compare(proposition(a), proposition(b)) == "equivalent"
    assert index(document(a, summary=b)).prove(Query(b, DAY))[0][0]["truth"]


@pytest.mark.parametrize(
    "text",
    [
        T,
        DUTY,
        S.replace("검사", "피고인"),
        S.replace("가상", "특수"),
        S.replace("작성", "교부"),
        S.replace("작성", "즉시 작성"),
        S.replace("가상", "예외적으로 가상"),
        S.replace("가상", "신청이 있는 경우 가상"),
    ],
)
def test_no_transfer(text):
    assert not index().prove(Query(text, DAY))[0]


def test_scope_and_implication():
    a = proposition("기록 및 서면이 모두 있는 경우에는 " + S)
    b = proposition("기록 및 서면 및 신청이 모두 있는 경우에는 " + S)
    assert compare(a, b) == "forward" and compare(b, a) == "reverse"
    assert compare(claim(S), claim(NEG)) == "contradiction"
    assert compare(claim(S), claim(DUTY)) == "insufficient"
    f = proposition("검사는 신청이 있는 경우 3일 이내에 서면을 제출해야 한다.")
    assert f.conditions and f.actors and f.objects and f.action and f.time
    assert f.trace()["effect"] == "duty"


def test_numbered_binding_and_mutation():
    d = document(
        summary="가. " + T + " 나. " + S,
        articles="가. 형법 제2조 나. 형사소송법 제100조 제1항",
    )
    idx = index(d)
    p = idx.prove(Query(S, DAY))[0][0]
    assert p["trace"][0]["item"] == 2 and p["trace"][0]["layout"] == "recovered"
    d["summary"] = S
    with pytest.raises(ValueError):
        idx.prove(Query(S, DAY))


def test_context_integrity():
    idx = index(document(S + " " + T))
    assert idx.prove(Query(S, DAY))[0]
    assert not index(document(S, summary=S + " " + T)).prove(Query(S, DAY))[0]
    assert not index(document(S, summary=PAIR)).prove(Query(S, DAY))[0]
    assert not index(document(PAIR, summary=S)).prove(Query(S, DAY))[0]
    assert not index(document(S, summary="[1] " + S + " [2] " + NEG)).prove(
        Query(S, DAY)
    )[0]


def test_no_projection_from_compound():
    idx = index(document(PAIR))
    assert not idx.prove(Query(S, DAY))[0]
    assert not idx.prove(Query(NEG + " " + LIMIT, DAY))[0]
    assert idx.prove(Query(PAIR, DAY))[0][0]["truth"]
    assert not idx.prove(Query(PAIR.replace("특수한", "임의의"), DAY))[0]
    assert challenges(idx)["unqualified_pass"] == 1


def test_missing_needs_independent_support():
    empty = document(summary="")
    assert not index(empty).prove(Query(S, DAY))[0]
    peer = document(ref="2016도220", day="2016-01-01", body="서문\n【이 유】\n" + S)
    idx = index(empty, peer)
    paths = idx.prove(Query(S, DAY))[0]
    assert len(paths) == 2 and any({"p10000", "p10001"} <= set(p["ids"]) for p in paths)
    assert idx.manifest == index(empty, peer, reverse=True).manifest
    assert len(index(empty, dict(peer, refs=empty["ref"])).prove(Query(S, DAY))[0]) == 1
    assert not index(empty, dict(peer, summary="")).prove(Query(S, DAY))[0]


def test_veto_and_order():
    idx = index()
    q = Query(S, DAY)
    assert not index(warning={"2015도100": DAY}).prove(q)[0]
    assert not index(other=document(NEG, ref="2016도110")).prove(q)[0]
    for key in ("context", "topic", "goal", "hold"):
        assert not idx.prove(replace(q, **{key: "추가 조건"}))[0]
    with pytest.raises(ValueError):
        idx.prove(replace(q, day="2021-01-01"))
    assert idx.prove(Query(NEG, DAY))[0][0]["truth"] is False


def test_merge_conflict():
    q = Query(S, DAY)
    routes = plan(q)
    m = dict(paths={"primary": [], "application": []}, stop="", detail={})
    extra = dict(
        paths={k: [] for k in routes if k not in m["paths"]},
        detail=dict(routes=routes, blocked=[]),
    )
    app = Automatic(index())
    assert app.decide(q, m, extra)[1]["stop"] == "proved"
    m["paths"]["primary"] = [
        proof(S, "same_text", False, [dict(id="p90000", hash=digest("other"), day=DAY)])
    ]
    assert app.decide(q, m, extra)[0]["state"] == "CONFLICT"


def test_blinding_and_docket_checks():
    prompt = "검사는 가상신청증빙문서를 작성할 수 있는지 여부"
    text = prompt + "(적극)"
    assert list(extra_prompts(text)) == list(extra_prompts(prompt + "(소극)"))
    i, query = next(extra_prompts(text))
    prediction = dict(item=i, prompt=digest(query), value=True)
    d = document(issue=text)
    assert body_sign(query, d) is True
    assert body_sign(query, document(NEG)) is False
    assert (
        diagnostics(dict(matched={}, additional={"x": prediction}), {"x": d})[
            "additional"
        ]["agreement"]
        == 1
    )
    with pytest.raises(ValueError):
        diagnostics(
            dict(matched={"x": prediction}, additional={"y": prediction}),
            {"x": d, "y": d},
        )


def test_short_claim_is_not_expanded():
    short = "검사는 가상문서를 작성할 수 있다."
    assert claim(short) is None
    assert not index(document(short)).prove(Query(short, DAY))[0]


def test_decline_date_and_intermediate_edition():
    idx = index(document(day="2021-02-01"))
    assert not idx.prove(Query(S, DAY))[0]
    doc = document()
    history = [
        dict(day=day, id="v" + day, rows={"cpa.100.1": dict(text=text, caution=False)})
        for day, text in (
            ("2011-01-01", "가상 규정"),
            ("2016-01-01", "변경된 규정"),
            ("2018-01-01", "가상 규정"),
        )
    ]
    tl = core.Timeline({"p10000": doc}, DAY, [], {})
    assert Aligned(Index(core.Book(tl, history))).status == {"history": 1}


@pytest.mark.parametrize(
    "ending",
    [
        "한편 다음과 같은 예외가 있다.",
        "이에 반하여 별도 제한이 있다.",
        "다만 다른 신청을 제외한다.",
    ],
)
def test_trailing_limit(ending):
    assert not index(document(body="【이 유】\n" + S + " " + ending)).prove(
        Query(S, DAY)
    )[0]


def test_unregistered_run(tmp_path):
    (tmp_path / "lock304").write_text("{}")
    with pytest.raises(ValueError, match="unregistered run"):
        validate(tmp_path)
    from tools.run_align304 import LOCK

    (tmp_path / "lock304").write_bytes(LOCK.read_bytes())
    (tmp_path / "audit304").write_text("{}")
    with pytest.raises(ValueError):
        validate(tmp_path)
