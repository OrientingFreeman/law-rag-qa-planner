import pytest
from law_rag.reasoning.inference_audit import inspect, summarize
from law_rag.reasoning.exam_live import digest


def test_195_diagnosis_is_exhaustive_without_answers():
    s = "신청이 있는 경우에는 법원은 기록을 송부해야 한다."
    a = dict(claim_id="x", text_hash=digest(s), blocked=False, proposal=None, candidates=[])
    c = dict(claim="x", state="UNKNOWN", proofs=[])
    d = dict(claim=s, context="")
    r = inspect("x", d, c, a, None)
    assert r["reason"] == "retrieval" and "truth" not in r and s not in str(r)
    a["candidates"] = [dict(id="k", eligible=True, differences=["condition", "effect"])]
    assert inspect("x", d, c, a, None)["reason"] == "scope"
    assert inspect("x", d, c, dict(a, blocked=True), None)["held"]
    with pytest.raises(ValueError):
        inspect("x", dict(d, claim=s + "!"), c, a, None)
    with pytest.raises(ValueError):
        summarize([r, r], 2)
    assert summarize([r], 1)["total"] == 1
