from types import SimpleNamespace

import pytest

from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.ground262_apply import Apply, principle
from law_rag.reasoning.ground262_cases import Rule
from law_rag.reasoning.ground262_cases import constitutional
from law_rag.reasoning.ground262_cases import split, shared, compact
from law_rag.reasoning.ground262_graph import Graph, link
from law_rag.reasoning.ground262_notes import annotate
from law_rag.reasoning.ground262_statutes import parse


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


def test_fact_application():
    raw = "다음 각 호의 어느 하나에 해당하는 경우에 신청이 없는 때에는 법원은 기록을 교부하여야 한다. 1. 사건이 종결된 때 2. 자료가 도착한 때"
    g = Graph(book({"cpa.1.1": dict(text=raw, items=True)}), {})
    engine = Apply(g)
    head = "사건이 종결되었다. 신청이 없다. 이 경우 "
    effect = "법원은 기록을 교부할 의무가 있다."
    paths = engine.review(head + effect)
    assert paths[0]["truth"] and len(paths[0]["facts"]) == 2 and paths[0]["trace"][0]["item"] == 1
    assert engine.review(head + effect.replace("있다", "없다"))[0]["truth"] is False
    for prefix in (
        "",
        "사건이 종결되었다. ",
        head.replace("없다", "있다"),
        head.replace("종결", "취소"),
    ):
        assert not engine.review(prefix + effect)
    assert not engine.review(head + effect.replace("법원", "검사"))
    g.nodes["cpa.1.1"] = "different"
    with pytest.raises(ValueError):
        engine.review(head + effect)


def test_disjunction_and_all_grounds():
    r = Rule(
        "witness", "조사관", ("수사담당조사관", "대리인또는당사자", "질문권"), "평등의원칙", ()
    )
    s = "형사소송구조상조사관은당사자가아닌제3자의지위에있으며조사관의증언에대해대리인또는당사자는질문권을보장받고있으므로수사담당조사관의증인적격을인정해도평등의원칙에반한다"
    assert principle(s, r) is False
    assert principle(s.replace("반한다", "반하지않는다"), r) is True
    for a, b in [
        ("또는", "및"),
        ("질문권", "열람권"),
        ("제3자", "제4자"),
        ("당사자", "피고인"),
        ("평등", "비례"),
    ]:
        assert principle(s.replace(a, b), r) is None


def test_hierarchy_direction():
    r = Rule("primary", "가상법", ("전체에걸쳐",), "직권주의", ())
    stem = "가상법은전체에걸쳐기본적으로"
    assert principle(stem + "당사자주의구조를취하고있고직권주의를가미한것으로이해된다", r) is False
    assert principle(stem + "직권주의구조를취하고있고당사자주의를가미한것으로이해된다", r) is None
    assert principle(stem + "직권주의구조를취하고있다", r) is True
    assert principle(stem.replace("전체", "일부") + "당사자주의구조를취하고있다", r) is None


def test_dual_basis_needs_both_parts():
    r = Rule("basis", "검토할권리", ("신청인의이익",), "모두의이익", ())
    text = "검토할권리는주로신청인의이익을보호하기위해인정된기본권이지만모두의이익에도근거가있다"
    assert principle(text, r) is True
    assert principle(text.replace("있다", "없다"), r) is False
    assert principle(text.replace("모두", "기관"), r) is None


def test_scoped_extraction_must_exclude_dissent_and_arguments():
    from tools.prepare_ground262 import extract

    raw = """<input id="detcSeq" value="7" />[전원재판부 2000헌바1, 2001. 1. 2.]
    <h4 id="yo">【결정요지】</h4><p class="pty4">근거입니다.재판관 가의 반대의견 다른내용</p>
    <p class="pty4_dep1">1.청구인의 주장</p><p class="pty4_dep1">2. 판단</p>
    <p class="pty4_dep1">결정 이유</p><p class="pty4_dep1">3.결론</p>
    <p class="pty4_dep1">4.반대의견</p>"""
    d = extract(raw, "7")
    assert d["reasons"] == "결정이유" and d["summary"] == "근거입니다."
    with pytest.raises(ValueError):
        extract(raw, "8")
    with pytest.raises(ValueError):
        extract(raw.replace("판단", "주장"), "7")


def test_other_acts_are_not_local_links():
    p = law("형법 제12조 및 제14조를 준용한다.")
    assert p.references == ("unresolved.12.0", "unresolved.14.0")
    assert not list(p.rules())


def test_embedded_sentence_end():
    from law_rag.reasoning.ground262_apply import sentences

    assert list(sentences("‘기록이다.’라고썼다.결정이다")) == ["‘기록이다.’라고썼다", "결정이다"]


def test_application_requires_subject_and_direction():
    from tools.score_ground262 import applications

    data = {"x": ("evaluation", "a", "modal", "premise", "claim", "entailment")}
    good = dict(query=digest("claim"), citations=["a"], value=True)
    for change, status in [
        ({}, "correct"),
        (dict(citations=["b"]), "different_source"),
        (dict(value=False), "reversed"),
        (dict(value=None, citations=[]), "unresolved"),
    ]:
        assert applications(data, {"x": dict(good, **change)})["all"][status] == 1
    for bad in [{}, {"x": dict(good, value=1)}, {"x": dict(good, query="other")}]:
        with pytest.raises(ValueError):
            applications(data, bad)


def test_cannot_score_unregistered_code(tmp_path, monkeypatch):
    from tools import score_ground262 as s

    lock = dict(role="development", version=262, code="stale", baseline=digest(s.read(s.base.LOCK)))
    monkeypatch.setattr(s, "LOCK", tmp_path / "registered")
    s.persist(s.LOCK, lock)
    s.persist(tmp_path / "lock262", lock)
    monkeypatch.setattr(s, "contrast", lambda *a: pytest.fail("opened scores"))
    with pytest.raises(ValueError, match="unregistered"):
        s.score(tmp_path, tmp_path)


def test_registered_replay_totals():
    from tools.run_ground262 import LOCK, DATA, code, base, read

    lock = read(LOCK)
    r = read(DATA / "exam_ground262_scores.json")
    assert r["lock"] == digest(lock) and lock["code"] == code()
    assert lock["role"] == "development" and lock["baseline"] == digest(read(base.LOCK))
    assert set(lock["predictions"]) == set(r["years"]) == {"2019", "2020"}
    assert r["overall"]["256"] == read(DATA / "exam_semantics256_scores.json")["overall"]["256"]
    change = r["transitions"]["256-262"]
    assert change["lost"] == change["reversed"] == 0
    assert change["added"] == r["new_agreement"]["correct"]
    for year, diag in r["diagnostics"].items():
        before, after = (r["years"][year][s] for s in ("256", "262"))
        assert after["answered"] == after["unresolved_per_question"]["0"]
        assert after["claims"] - before["confirmed"] == sum(diag["status"].values())
        assert after["confirmed"] - before["confirmed"] == diag["status"].get("proved", 0)
        assert not diag["controls"]["unsafe"]
        assert diag["controls"]["rules"] == diag["controls"]["reapplied"]
    counts = r["contrast"]
    for field, total in counts["all"].items():
        assert total == sum(row.get(field, 0) for k, row in counts.items() if k != "all")
    total = counts["all"]
    assert total["count"] == total["correct"] + total["safe_hold"] + total["unresolved"]
    assert counts["actor"]["count"] + counts["time"]["count"] == total["safe_hold"]
