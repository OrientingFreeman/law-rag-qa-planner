import pytest
from law_rag.reasoning.ground262_cases import split, shared, compact


def test_quoted_and_nested():
    s = "처분을한때에는‘있는경우에는’이라는말이없는한기록을제출하여야한다"
    g, e = split(s)
    assert len(g) == 2 and "".join(g) + e == s and e == "기록을제출하여야한다"
    assert compact("조문(條文) 1,000원(예외)") == "조문1,000원(예외)"


def test_shared_excludes_ambiguous():
    doc = dict(ref="fixture", day="2000-01-01", summary="지원은 의무", reasons="지원은의무")
    p = r"지원은(?P<kind>의무|재량)"
    assert shared("c", doc, p)[0]["kind"] == "의무"
    for bad in ("지원은재량", "지원은의무지원은의무", ""):
        assert not shared("c", dict(doc, reasons=bad), p)


from law_rag.reasoning.ground262_statutes import parse
from law_rag.reasoning.exam_live import digest


def law(raw, **extra):
    return parse(
        "cpa.1.1", dict(text=raw, **extra), dict(id="cpa.1.1", day="2019-01-01", hash=digest(raw))
    )


def test_proviso_and_incorporation():
    p = law("법원은 자료를 열람할 수 있다. 단, 동의가 없으면 예외로 한다.")
    assert p.proviso and not list(p.rules())
    p = law("제12조의2 제3항을 준용한다.")
    assert p.references == ("cpa.12-2.3",) and p.incorporates and not list(p.rules())
    with pytest.raises(ValueError):
        parse("cpa.1.1", dict(text="문장"), dict(id="cpa.1.1", hash="mismatch"))


def test_item_guard_cannot_be_lost():
    s = "다음 각 호의 어느 하나에 해당하는 경우에 신청이 없는 때에는 법원은 기록을 송부하여야 한다. 1. 사건이 종결된 때 2. 기록이 도착한 때"
    p = law(s, items=True)
    a, b = p.rules()
    assert len(a.conditions) == len(b.conditions) == 2 and a.conditions[0] != b.conditions[0]
    assert a.authority[0]["item"] == 1
    assert not list(law(s.replace("2.", "3."), items=True).rules())
    assert not list(law(s.replace("어느 하나", "모두"), items=True).rules())
    assert not list(law(s, items=True, caution=True).rules())


from types import SimpleNamespace
from law_rag.reasoning.ground262_notes import annotate


def source():
    return dict(
        author="테스트",
        issued="2012-01-01",
        chapters={"1": "서론"},
        data=dict(
            schema_version="0.1.0",
            manifest=dict(
                document_id="local",
                title="예제",
                edition="2",
                source_type="authored_fixture",
                rights_status="authored",
                page_start=1,
                page_end=1,
            ),
            pages=[
                dict(
                    page_number=1,
                    printed_page_label="17",
                    text="통설은 이 제도의 취지를 설명한다. 헌재 2009헌바1 판례를 검토한다. 필자는 원칙을 강조한다. 가상절차란 자료를 검토하는 절차를 말한다.",
                )
            ],
        ),
    )


def test_annotation_attribution_and_date():
    t = SimpleNamespace(day="2019-01-01", docs={}, held=set())
    b = SimpleNamespace(tl=t, day=t.day, titles={})
    refs = {"cc": dict(ref="2009헌바1", day="2011-01-01")}
    rows = annotate(b, {}, refs, [source()])
    assert rows[0]["roles"] == ["theory"] and "purpose" in rows[0]["facets"]
    assert rows[1]["targets"] == ["cc"] and rows[2]["roles"] == ["author"]
    assert rows[-1]["definition"] and rows[-1]["printed"] == "17"
    assert all(n["role"] == "review_only" and "truth" not in n for n in rows)
    assert not annotate(b, {}, refs, [dict(source(), issued="2010-01-01")])[1]["targets"]
    for bad in [dict(source(), chapters={}), dict(source(), issued="2021-01-01")]:
        with pytest.raises(ValueError):
            annotate(b, {}, refs, [bad])


from law_rag.reasoning.ground262_graph import Graph, link
from law_rag.reasoning.ground262_cases import Rule


def book(rows=None):
    t = SimpleNamespace(day="2020-01-01", docs={}, held=set())
    return SimpleNamespace(
        day=t.day,
        tl=t,
        titles={},
        current={"rows": rows or {}},
        law=lambda k, p, **kw: dict(
            id="cpa." + k, hash=digest(rows["cpa." + k]["text"]), day=t.day
        ),
    )


def test_graph_integrity():
    b = book({"cpa.1.1": dict(text="신청이 있는 때에는 기록을 송부하여야 한다.")})
    g = Graph(b, {})
    (k,) = g.rules
    assert g.validate(k).effect == "기록을송부하여야한다"
    g.edges[k].remove(("supported_by", "cpa.1.1"))
    with pytest.raises(ValueError):
        g.validate(k)
    with pytest.raises(ValueError):
        g.add(Rule("late", "s", (), "t", ({"day": "2030-01-01", "id": "a", "hash": "x"},)))


def test_constitutional_link_needs_continuity():
    b = book()
    b.law = lambda *a, **kw: None
    d = dict(reasons="제161조의2")
    r = Rule("witness", "x", (), "y", (dict(day="2001-01-01", document=digest(d)),))
    assert link(b, d, r) is None
    with pytest.raises(ValueError):
        link(b, dict(d, reasons=""), r)
