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
