import pytest
from law_rag.reasoning.subsumption_audit import diagnose, digest


def test_first_barrier_is_diagnostic_only():
    s = "구속된 피고인은 보석을 청구할 수 있다."
    assert diagnose(s, dict(status="held"), None, {}) == dict(first="held")
    old = dict(status="unmatched", identity=digest(s), candidates=[])
    row = dict(query=dict(identity=digest(s)), ranks=dict(hybrid=["a"]))
    docs = {"a": dict(issue=s, summary="")}
    assert diagnose(s, old, row, docs)["first"] == "no_aligned_reasons"
    old["candidates"] = [("a", "hash")]
    assert diagnose(s, old, row, docs)["first"] == "unverified_elements"
    with pytest.raises(ValueError):
        diagnose(s + "?", old, row, docs)
    assert diagnose(s, dict(old, status="veto"), row, docs)["first"] == "veto"


from law_rag.reasoning.subsumption_rank import rank
from law_rag.reasoning.passage_query import query


def test_rank_keeps_lexical_and_rejects_future():
    q = query("보강증거가 될 수 있다.")
    docs = {
        str(i): dict(issue="보강증거", summary="", articles="", day="2019-01-01") for i in range(30)
    }
    b = list(docs)[:20]
    rows = dict(bm25=b, dense=list(docs)[10:], hybrid=list(reversed(b)))
    keys = rank(q, rows, docs, "2020-01-01")
    assert keys[:20] == b and len(set(keys)) == 25
    docs["29"]["day"] = "2021-01-01"
    with pytest.raises(ValueError):
        rank(q, rows, docs, "2020-01-01")
