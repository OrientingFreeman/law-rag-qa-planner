import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import pytest

from law_rag.reasoning.auto582 import Reader, Shadow, coverage, request
from law_rag.reasoning.integrated274_core import Query

LINE = "검사가 신청한 경우 법원은 선고 전에 기록을 제출할 수 있다."
Q = Query(LINE, "2015-09-23")


def doc(key, text=LINE, day="2010-01-01"):
    return dict(
        key=key, day=day, body="【이유】\n" + text, summary=text, heading="신청과 제출"
    )


def test_counter_preserves_direction_and_facts():
    q = request(Q)
    assert q.opposite == "검사가신청한경우법원은선고전에기록을제출할수없다"
    assert q.facts and q.requirements and q.words
    assert coverage(q.facts, q.facts) == 1
    assert coverage(q.facts, set()) == 0
    neg = doc("a", LINE.replace("있다", "없다"))
    c, log = Reader([neg]).decide(Q)
    assert log["hits"] == ["a"] and c["state"] == "FALSE"
    c, _ = Reader([neg, doc("b")]).decide(Q)
    assert c["state"] == "CONFLICT" and c["review"]


def test_dated_ranking_and_stable_ties():
    docs = [doc(str(i)) for i in range(24)]
    earlier = Reader(docs)
    later = Reader([doc("future", day="2020-01-01"), *reversed(docs)])
    assert earlier.decide(Q) == later.decide(Q)
    assert later.rank(Q) == sorted(d["key"] for d in docs)[:20]
    assert later.rank(replace(Q, day="2001-01-01")) == []


def test_retrieval_without_authority_cannot_prove():
    d = dict(doc("reason"), heading="", summary="")
    e = dict(doc("head"), heading=LINE, body="", summary="")
    c, log = Reader([d, e]).decide(Q)
    assert set(log["hits"]) == {"head", "reason"}
    assert not log["eligible"] and not c["proofs"] and c["state"] == "UNKNOWN"
    c, _ = Reader([doc("a")]).decide(replace(Q, context="별도 사실관계"))
    assert c["review"] and not c["proofs"]


def test_concept_only_is_search_only():
    q = replace(Q, text="자백")
    d = dict(doc("a"), summary="보강법칙", heading="", body="")
    c, log = Reader([d]).decide(q)
    assert log["hits"] == ["a"] and c["state"] == "UNKNOWN"


def test_shadow_never_changes_integrated_review():
    prior = dict(state="UNKNOWN", review=True)
    primary = SimpleNamespace(decide=lambda *args: (prior, dict(stop="veto")))
    c, trace = Shadow(primary, Reader([doc("a")])).decide(Q, None, None)
    assert c is prior and trace["stop"] == "veto"
    assert trace["auto582"]["check"]["state"] == "TRUE"
    detached = SimpleNamespace(decide=lambda _: ({"query": "detached"}, {}))
    with pytest.raises(ValueError):
        Shadow(primary, detached).decide(Q, None, None)


@pytest.mark.parametrize("stage", [570, 576, 582])
def test_aggregate_denominators(stage):
    path = (
        Path(__file__).resolve().parents[1]
        / "evaluation/datasets"
        / f"exam_auto{stage}.json"
    )
    report = json.loads(path.read_bytes())
    assert report["stage"] == stage and report["route"] == "autonomous_court_only"
    assert set(report["years"]) == {"2014", "2019", "2020"}
    for y, n in zip(["2014", "2019", "2020"], [84, 79, 80]):
        row = report["years"][y]
        assert row["questions"] == 20 and row["correct"] <= row["answered"] <= 20
        assert sum(row["stops"].values()) == n == row["claims"]
        assert row["confirmed"] == row["stops"].get("proved", 0)
    r = report["retrieval"]
    assert (
        r["hits"]["1"]
        <= r["hits"]["5"]
        <= r["hits"]["20"]
        <= r["present"]
        <= r["references"]
        == 26
    )
    if stage == 582:
        b = r["breakdown"]
        assert sum(b.values()) == 26
        assert r["with_eligible_sentence"] == b["retrieved_with_rule"]
