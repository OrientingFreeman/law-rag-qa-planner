import json
from types import SimpleNamespace
import pytest
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_composite import CompositeGrounding


def unit(key, body):
    return Unit(key, key, "", body, "p12345", "2019-01-01", "precedent_review")


def engine(units):
    return SimpleNamespace(day="2020-09-26", sources={u.key: u for u in units})


def test_trace_separates_recall_ranking_and_budget():
    a, b = "증거보전절차와 증인신문 " * 25, "항소심판결과 상소이유 " * 28
    g = CompositeGrounding(engine([unit("a", a), unit("b", b)]))
    trace = g.diagnose(["질문?", a, b, "없는 자료", "X"])
    assert [o["status"] for o in trace["options"]] == ["hit", "budget", "miss", "miss"]
    assert trace["options"][1]["rejected"] == ["character_budget"]
    assert trace["options"][3]["rejected"] == ["no_overlap"]
    for o in trace["options"]:
        t = o["trace"]
        assert t["recalled"] == sum(
            t[k] for k in ("outside_shortlist", "weak_overlap", "below_threshold", "qualified")
        )
    assert "증거보전" not in json.dumps(trace, ensure_ascii=False)


def test_budget_fallback_sharing_and_whole_units():
    from law_rag.reasoning.exam_budget import pack, render

    row = ["질문?", "하나", "둘", "셋", "넷"]
    s = engine(
        [unit("a", "가" * 500), unit("b", "제외하는 경우를 보존한다."), unit("c", "나" * 15)]
    ).sources
    r = pack(
        row,
        "2020-09-26",
        s,
        [[(1, "a"), (0.4, "b")], [(0.5, "b")], [(0.8, "c")], []],
        len,
        extra=130,
    )
    assert r["assigned"] == {0: "b", 1: "b", 2: "c"}
    assert r["used_tokens"] <= r["ceiling"] and len(r["hits"]) == 2
    assert s["b"].text in render(row, r["hits"], s, "2020-09-26")
    with pytest.raises(ValueError):
        pack(row, "2020-09-26", s, [], len, context=10)
    with pytest.raises(ValueError):
        pack(row, "2018-09-26", s, [[(1, "a")]], len)


def test_case_import_deduplicates_and_respects_changed_dockets(tmp_path):
    from law_rag.reasoning.exam_library import collect, extend_cases, load_cache, fingerprint

    row = dict(
        법원명="대법원",
        사건번호="2011도998877",
        선고일자="20111230",
        판시사항="쟁점",
        판결요지="검토용 판단",
        참조조문="형사소송법",
        참조판례="",
        판례정보일련번호="998877",
    )
    docs = collect(
        [dict(row, 판결요지="별개의견"), dict(row, 판시사항="[1] 첫째 [2] 둘째"), row, row]
    )
    assert len(docs) == 1 and docs["p998877"]["rows"]["1"]["text"] == "검토용 판단"
    file = tmp_path / "docs"
    file.write_text("{}")
    with pytest.raises(ValueError):
        load_cache(file, fingerprint(docs))
    case = docs["p998877"]
    e = engine([])
    e.changed = set()
    extend_cases(e, {**docs, "p800000": dict(case, day="2021-01-01", changed=[row["사건번호"]])})
    assert list(e.sources) == ["p998877.1"]
    e.changed.add(row["사건번호"])
    extend_cases(e, docs)
    assert not e.sources


def test_edition_selection_stops_at_cutoff_without_resurrecting_deleted_rules():
    from law_rag.reasoning.exam_editions import supplements

    def edition(key, day, text):
        return dict(id=key, day=day, rows={"2-1.1": text}, law="005988", titles={"2-1": "예시"})

    docs = {
        "l1": edition("l1", "2020-01-01", "당시 규칙"),
        "l2": edition("l2", "2020-09-27", "개정 규칙"),
        "l3": edition("l3", "2021-05-01", "삭제"),
    }
    assert not list(supplements(docs, "2019-12-31"))
    (u,) = supplements(docs, "2020-09-26")
    assert u.text == "당시 규칙" and u.ref == "형사소송규칙 제2조의1 제1항"
    assert next(supplements(docs, "2020-09-27")).previous == ("l1",)
    assert not list(supplements(docs, "2021-05-01"))


def test_queries_keep_negation_and_do_not_use_neighboring_propositions():
    from law_rag.reasoning.exam_queries import expand

    q = expand("검사가 구속된 경우에 대한 설명으로 옳은 것은? ㄱ. 다른 명제", "기소할 수 없다.")
    assert q.actor == "검사가" and q.original == "기소할 수 없다."
    assert "다른 명제" not in q.contextual
    assert any("공소제기" in s for s in q.alternatives)
    assert all("없다" in s for s in q.alternatives)
    assert not expand("검사가 또는 법원이 판단할 사항?", "해당한다").actor


def test_bm25_normalizes_legal_phrases_and_ranks_rare_terms():
    from law_rag.reasoning.exam_hybrid import BM25

    b = BM25({"a": "법원의 판결", "b": "법원의 기소 관련 판결", "c": "항고인의 이의신청"})
    assert max(b.rank("공소제기 관련 판결").items(), key=lambda x: x[1])[0] == "b"
    assert b.rank("") == {}


def test_hybrid_cache_checks_order_and_bytes(tmp_path):
    np = pytest.importorskip("numpy")
    from law_rag.reasoning.exam_hybrid import matrix

    cache = tmp_path / "vectors"
    encoder = SimpleNamespace(encode=lambda xs: np.ones((len(xs), 384)))
    a = matrix(["a", "b"], encoder, cache)
    assert np.allclose(a, matrix(["a", "b"], None, cache))
    with pytest.raises(ValueError, match="mismatch"):
        matrix(["b", "a"], None, cache)
    with np.load(cache) as data:
        saved = dict(data)
    saved["matrix"][0, 1] = 4
    with cache.open("wb") as f:
        np.savez(f, **saved)
    with pytest.raises(ValueError, match="mismatch"):
        matrix(["a", "b"], None, cache)
