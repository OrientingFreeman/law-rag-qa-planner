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
