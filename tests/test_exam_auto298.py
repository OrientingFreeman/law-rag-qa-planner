"""Synthetic statements only. Do not read a local exam or opinion archive."""

from dataclasses import replace
import pytest

from law_rag.reasoning.auto298_apply import Automatic, Index
from law_rag.reasoning.auto298_frame import parse, PAIRS
from law_rag.reasoning.auto298_scope import extract, certify
from law_rag.reasoning.auto298_text import paragraphs
from law_rag.reasoning.auto298_graph import references
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_routes import plan
from law_rag.reasoning.meaning_norm import proof
from tools.run_auto298 import LOCK, core
from tools.probes_auto298 import unique_questions, probe_sign, licensed
from tools.score_auto298 import grade_issues, validate

DAY = "2020-09-26"
TEXT = "검사는 특별한 사정이 없는 한 가상의 자료가 있는 경우 서면을 제출할 수 있다."
NO = TEXT.replace("수 있다", "수 없다")
Q = Query(TEXT, DAY)


def document(s=TEXT, **kwargs):
    d = dict(
        body="【이 유】\n" + s,
        summary=s,
        issue="가상의 자료가 있는 경우 서면을 제출할 수 있는지 여부(적극)",
        articles="형사소송법 제100조 제1항",
        kind="판결",
        day="2015-01-01",
        ref="2015도100",
        refs="",
    )
    d.update(kwargs)
    return d


def edition(day="2011-01-01", text="가상 규정"):
    return dict(
        day=day, id="edition" + day, rows={"cpa.100.1": dict(text=text, caution=False)}
    )


def index(doc=None, other=None, history=None, warnings=None, reverse=False):
    docs = {"p10000": doc or document()}
    if other:
        docs["p10001"] = other
    book = core.Book(
        core.Timeline(docs, DAY, [], warnings or {}), history or [edition()]
    )
    return Index(book, reverse=reverse)


def test_raw_offsets_and_masked_body():
    doc = document(
        body=TEXT
        + "\n【이 유】\n1. "
        + TEXT
        + "\n이 사건 원심의 판단은 위법하다.\n상고를 기각한다."
    )
    parts = paragraphs(doc)
    assert [p.kind for p in parts] == ["principle", "application", "conclusion"]
    (rule,) = extract("p10000", doc)
    assert rule.start > len(TEXT)
    assert rule.raw_hash == digest(doc["body"][rule.start : rule.end])
    assert certify(rule, doc)["item"] == 0
    with pytest.raises(ValueError):
        certify(rule, dict(doc, body=doc["body"].replace("검사", "판사")))


@pytest.mark.parametrize("effect", PAIRS)
def test_signed_modal_roundtrip(effect):
    a, b = (
        parse("검사는 가상의 자료를 특별한 사정 없이 제출" + suffix)
        for suffix in PAIRS[effect]
    )
    assert a.effect == b.effect == effect
    assert a.sign and not b.sign and a.key == b.key
    assert parse(a.sentence(True)) == b


def test_index_and_complete_proof():
    idx = index()
    assert idx.status == {"accepted": 1}
    f = parse(TEXT)
    assert f.roles and f.conditions and f.limits
    for claim, expected in [(TEXT, True), (NO, False)]:
        paths, reason = idx.prove(Query(claim, DAY))
        assert reason == "proved" and len(paths) == 1
        p = paths[0]
        assert p["truth"] is expected
        assert p["ids"] == ["p10000", "cpa.100.1"]
        assert p["trace"][0]["obligations"]
    assert licensed(idx)["drop_pass"] == len(f.conditions) + len(f.limits)
    idx.book.tl.docs["p10000"]["summary"] = NO
    with pytest.raises(ValueError):
        idx.prove(Q)


@pytest.mark.parametrize(
    "old,new",
    [
        ("검사", "피고인"),
        ("특별한 사정이 없는 한", ""),
        ("가상의 자료가 있는 경우", ""),
        ("있는 경우", "없는 경우"),
        ("서면", "도면"),
        ("제출할 수 있다", "제출해야 한다"),
        ("서면", "즉시 서면"),
    ],
)
def test_scope(old, new):
    assert not index().prove(Query(TEXT.replace(old, new), DAY))[0]


def test_duty_alias_and_context():
    duty = TEXT.replace("할 수 있다", "해야 한다")
    idx = index(document(duty))
    q = Query(duty.replace("해야 한다", "할 의무가 있다"), DAY)
    assert idx.prove(q)[0][0]["truth"]
    for key in ("context", "topic", "goal", "hold"):
        assert idx.prove(replace(q, **{key: "가정"})) == ([], "scope")
    with pytest.raises(ValueError):
        idx.prove(replace(q, day="2019-01-01"))


@pytest.mark.parametrize(
    "doc",
    [
        document(body=TEXT),
        document(body="【이 유】\n" + TEXT + "\n다만 별도의 사정이 있으면 달리 본다."),
        document(body="【이 유】\n" + TEXT + "\n【이 유】\n" + TEXT),
        document(kind="전원합의체 판결"),
        document(summary=NO),
        document(summary="[1] " + TEXT + " [2] " + TEXT),
        document(summary="원칙적으로 " + TEXT),
        document(day="2021-01-01"),
        document(articles="형사소송법 제100조, 형법 제1조"),
        document(articles="형사소송법 제100조 제2항"),
    ],
)
def test_review_or_skip(doc):
    assert not index(doc).prove(Q)[0]


def test_reference_units_and_reversion():
    assert references("[1] 형사소송법 제100조의2 제1항, 제2항 [2] 형법 제1조", 1) == (
        ("100-2", "1"),
        ("100-2", "2"),
    )
    s = TEXT.replace("서면", "제101조에 따라 서면")
    assert index(document(s)).status == {"references": 1}
    history = [edition(), edition("2016-01-01", "변경"), edition("2017-01-01")]
    assert index(history=history).status == {"history": 1}
    history[1] = edition("2016-01-01")
    history[1]["rows"]["cpa.100.2"] = dict(text="추가", caution=False)
    assert index(document(articles="형사소송법 제100조"), history=history).status == {
        "history": 1
    }


@pytest.mark.parametrize(
    "tail",
    [
        "사안이 달라 원용하기 적절하지 않다",
        "범위에서만 인정된다",
        "더 이상 유지할 수 없다",
    ],
)
def test_later_limit(tail):
    later = document(day="2017-01-01", ref="2017도100", body="2015도100 판결은 " + tail)
    assert index(other=later).status == {"review": 1}
    assert index(other=dict(later, day="2022-01-01")).status == {"accepted": 1}


def test_counterevidence_and_order():
    other = document(NO, ref="2015도101", summary="")
    idx = index(other=other)
    assert idx.manifest == index(other=other, reverse=True).manifest
    assert idx.prove(Q) == ([], "disputed")
    assert index(other=document()).status == {"review": 2}


def test_common_resolution():
    app = Automatic(index())
    routes = plan(Q)
    main = dict(paths={"primary": [], "application": []}, stop="", detail={})
    rest = dict(
        paths={k: [] for k in routes if k not in main["paths"]},
        detail=dict(routes=routes, blocked=[]),
    )
    verdict, log = app.decide(Q, main, rest)
    assert log["stop"] == "proved" and log["review280"]["automatic_paths"] == 1
    main["paths"]["primary"] = [
        proof(
            TEXT, "same_text", False, [dict(id="p20000", hash=digest("other"), day=DAY)]
        )
    ]
    assert app.decide(Q, main, rest)[0]["state"] == "CONFLICT"


def test_masking_and_grading():
    a = document()
    b = dict(a, issue=a["issue"].replace("적극", "소극"))
    ((i, prompt),) = unique_questions(a)
    assert list(unique_questions(b)) == [(i, prompt)]
    assert list(unique_questions(dict(a, issue="선행 적극 여부(소극)"))) == []
    assert probe_sign(prompt, extract("p", a)) is probe_sign(prompt, extract("p", b))
    row = dict(item=i, prompt=digest(prompt), value=True)
    assert grade_issues({"p": row}, {"p": a})["agreement"] == 1
    assert grade_issues({"p": row}, {"p": b})["disagreement"] == 1
    with pytest.raises(ValueError):
        grade_issues({"p": dict(row, prompt="altered")}, {"p": a})


def test_unregistered_run(tmp_path):
    (tmp_path / "lock298").write_text("{}")
    with pytest.raises(ValueError, match="unregistered run"):
        validate(tmp_path, tmp_path)
    (tmp_path / "lock298").write_bytes(LOCK.read_bytes())
    (tmp_path / "audit298").write_text("{}")
    with pytest.raises(ValueError):
        validate(tmp_path, tmp_path)
