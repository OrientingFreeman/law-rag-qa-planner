"""Synthetic citation, continuity and end-to-end proof controls."""

from dataclasses import replace
import pytest
from law_rag.reasoning.cite310_text import NAMES, scan, Unit
from law_rag.reasoning.cite310_resolve import resolve
from law_rag.reasoning.cite310_bind import Link, catalogue
from law_rag.reasoning.cite310_laws import library, Edition, application
from law_rag.reasoning.cite310_history import Move, verify, verify_all
from law_rag.reasoning.cite310_index import Linked
from law_rag.reasoning.auto298_apply import Index, Automatic
from law_rag.reasoning.align304_apply import Aligned
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_routes import plan
from law_rag.reasoning.meaning_norm import proof
from tools.run_cite310 import core, LOCK
from tools.score_cite310 import validate
from tools.probes_cite310 import audit_links

START = "2010-01-01"
AT = "2015-03-02"
DAY = "2020-09-26"
REF = "형사소송법 제100조 제1항 제1호"
S = REF + "에 따라 검사는 가상문서를 지정된 기관에 제출할 수 있다."
TEXT = "다음 각 호의 가상 규정. 1. 서면 제출. 다만 별도 예외가 있다. 2. 구술 요구."
U = Unit("cpa", "100", "1", "1")


@pytest.mark.parametrize("name,code", list(NAMES.items()))
def test_law(name, code):
    text = "앞말 「" + name + "」 제100조의2 제1항 제3호 (가)목 단서에 따라"
    (m,) = scan(text, 17)
    assert m.unit == Unit(code, "100-2", "1", "3", "가", "단서")
    assert digest(text[m.start - 17 : m.end - 17]) == m.raw_hash


@pytest.mark.parametrize(
    "phrase,expected",
    [
        ("같은 법 제200조", Unit("cpa", "200")),
        ("같은 조 제2항", Unit("cpa", "100", "2")),
        ("동항 제2호", Unit("cpa", "100", "1", "2")),
        ("위 규정", U),
        ("위 단서", replace(U, part="단서")),
        ("제2호", replace(U, item="2")),
        ("제200조 제3항", Unit("cpa", "200", "3")),
    ],
)
def test_resolution(phrase, expected):
    a, b = resolve(REF + ", " + phrase).refs
    assert b.unit == expected and b.anchors == (
        (a.mention.start, a.mention.end, a.mention.raw_hash),
    )


def test_previous_paragraph():
    result = resolve("전항 본문", previous=resolve("형사소송법 제122조 제2항").refs)
    assert result.refs[0].unit == Unit("cpa", "122", "1", part="본문")
    assert resolve("전항", previous=resolve(REF).refs).stop


@pytest.mark.parametrize(
    "text",
    [
        "같은 법 제3조",
        "형사소송법 제10조 및 형법 제1조, 같은 법 제3조",
        "형법 제1조, 제2조, 같은 조 제3항",
        "구 형법 제10조",
        "군형법 제4조",
        "지방세법 제10조",
        "형사소송법 제3조 내지 제7조",
        "형법 제3조 및 제4조, 위 규정",
        "전조",
        "위 단서",
    ],
)
def test_unsafe(text):
    assert resolve(text).stop


def test_scope_of_reference_list():
    assert len(list(catalogue("[1] " + REF + " / [2] 형법 제1조"))) == 2
    assert not list(catalogue("알 수 없는 법률, " + REF))
    assert not list(catalogue("[1] " + REF + " [3] 형법 제1조"))


def edition(day=START, text=TEXT, key="100.1", source="first", law="cpa", **flags):
    return Edition(law, day, source, {key: dict(text=text, **flags)})


def check(versions, unit=U, moves=()):
    return verify(unit, library(versions, DAY), AT, DAY, moves)


def test_time_bounds():
    assert check([edition("2018-01-01")])[0] == "no_edition"
    assert check([edition("2021-01-01")])[0] == "unavailable"
    assert check([edition(), edition("2021-01-01", "삭제")])[0] == "verified"
    assert (
        check([edition(), edition("2016-01-01", TEXT + " <개정 2016. 1. 1.>")])[0]
        == "verified"
    )
    with pytest.raises(ValueError):
        check([edition(), edition()])


@pytest.mark.parametrize(
    "after,reason",
    [
        (TEXT + " 다만 추가.", "exception"),
        (TEXT + " 하여야 한다.", "effect"),
        (TEXT + " 3일 이내", "condition"),
        (TEXT + " 내용", "wording"),
        ("삭제", "transition"),
    ],
)
def test_changes_survive_reversion(after, reason):
    assert (
        check([edition(), edition("2018-01-01", after), edition("2019-01-01")])[0]
        == reason
    )
    assert (
        check(
            [
                edition(),
                edition("2018-01-01", after),
                edition("2018-01-01", source="other"),
            ]
        )[0]
        == reason
    )


def test_renumber_needs_review_and_same_text():
    versions = [edition(), edition("2018-01-01", key="101.1")]
    move = Move("cpa", "2018-01-01", "100", "101", "review-source")
    assert check(versions)[0] == "unit_absent"
    assert check(versions, moves=[move])[1][0]["relocations"] == ["review-source"]
    assert check(versions, moves=[move, move])[0] == "ambiguous_move"
    assert (
        check([edition(), edition("2018-01-01", TEXT + "변경", "101.1")], moves=[move])[
            0
        ]
        == "wording"
    )


def test_subunit_and_proviso():
    assert check([edition()], replace(U, part="단서"))[0] == "verified"
    assert check([edition()], replace(U, item="2", part="단서"))[0] == "subunit"
    assert check([edition()], replace(U, item="3"))[0] == "subunit"
    assert check([edition(transition=True)])[0] == "transition"
    assert check([edition(caution=True)])[0] == "transition"
    assert (
        check(
            [edition(text="1. 가. 문서 제출 나. 문서 교부")], replace(U, letter="나")
        )[0]
        == "verified"
    )


def test_no_partial_multi_law_paths():
    branches = resolve(REF + " 및 형사소송규칙 제4조를 준용한다.").refs
    link = Link("linked", branches, tuple(b.unit for b in branches))
    assert application(link, "준용")["relations"][-1][1] == "mutatis_mutandis"
    assert verify_all(link, library([edition()], DAY), AT, DAY) == ("unavailable", [])
    catalog = library([edition(), edition(key="4.0", law="rules")], DAY)
    assert len(verify_all(link, catalog, AT, DAY)[1]) == 2
    assert application(Link("linked", units=(U,)), "다른 규정에도 불구하고") is None
    neg = resolve("형법 제5조를 적용하지 아니한다").refs
    assert (
        application(Link("linked", neg, (neg[0].unit,)), "적용하지 아니한다")[
            "relations"
        ][0][1]
        == "excluded"
    )


def doc(**kwargs):
    d = dict(
        ref="2015도100",
        day=AT,
        kind="판결",
        body="【이 유】\n" + S,
        articles=REF,
        issue="",
        summary=S,
        refs="",
    )
    d.update(kwargs)
    return d


def engine(d, other=None, reverse=False):
    docs = {"p10000": d}
    if other:
        docs["p10001"] = other
    tl = core.Timeline(docs, DAY, [], {})
    h = [
        dict(id="first", day=START, rows={"cpa.100.1": dict(text=TEXT, caution=False)})
    ]
    source = Index(core.Book(tl, h), reverse=reverse)
    return Linked(source, Aligned(source, reverse), library([edition()], DAY))


def test_index_and_trace():
    d = doc()
    idx = engine(d)
    paths, why = idx.prove(Query(S, DAY))
    assert why == "proved" and len(paths) == 1
    trace = paths[0]["trace"]
    assert trace[0]["binding"]["source"] == "direct" and trace[1]["history"]
    assert (
        idx.prove(Query(S.replace("수 있다", "수 없다"), DAY))[0][0]["truth"] is False
    )
    assert not idx.prove(Query(S.replace("제1호", "제2호"), DAY))[0]
    assert not idx.prove(Query(S, DAY, context="추가 사실"))[0]
    assert audit_links(idx)["counts"]["wrong_rejected"] == 1
    d["articles"] = ""
    with pytest.raises(ValueError):
        idx.prove(Query(S, DAY))


@pytest.mark.parametrize(
    "articles",
    [
        REF.replace("제1호", "제2호"),
        "",
        "형법 제100조 제1항 제1호",
        REF + " 및 형법 제3조",
        REF + " 및 제2항",
    ],
)
def test_wrong_or_missing_references(articles):
    assert not engine(doc(articles=articles)).prove(Query(S, DAY))[0]


def test_missing_summary_needs_independent_authority():
    d = doc(summary="", articles="[1] 형법 제3조 [2] " + REF)
    solo = engine(d)
    assert solo.breakdown["unmapped"]["outcomes"] == {"no_corroboration": 1}
    assert not solo.prove(Query(S, DAY))[0]
    peer = doc(ref="2016도10", day="2016-01-01", body="머리말\n【이 유】\n" + S)
    idx = engine(d, peer)
    assert idx.manifest == engine(d, peer, True).manifest
    assert len(idx.prove(Query(S, DAY))[0]) == 2
    assert len(engine(d, dict(peer, refs=d["ref"])).prove(Query(S, DAY))[0]) == 1
    assert not engine(d, dict(peer, body=d["body"], summary="")).prove(Query(S, DAY))[0]


def test_collision():
    q = Query(S, DAY)
    routes = plan(q)
    m = dict(paths={"primary": [], "application": []}, stop="", detail={})
    extra = dict(
        paths={k: [] for k in routes if k not in m["paths"]},
        detail=dict(routes=routes, blocked=[]),
    )
    app = Automatic(engine(doc()))
    assert app.decide(q, m, extra)[1]["stop"] == "proved"
    m["paths"]["primary"] = [
        proof(S, "same_text", False, [dict(id="p90000", hash=digest("other"), day=DAY)])
    ]
    assert app.decide(q, m, extra)[0]["state"] == "CONFLICT"


def test_unregistered_run(tmp_path):
    (tmp_path / "lock310").write_text("{}")
    with pytest.raises(ValueError, match="unregistered run"):
        validate(tmp_path)
    (tmp_path / "lock310").write_bytes(LOCK.read_bytes())
    (tmp_path / "audit310").write_text("{}")
    with pytest.raises(ValueError):
        validate(tmp_path)
