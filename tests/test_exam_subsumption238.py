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
