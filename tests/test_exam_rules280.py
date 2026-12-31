import pytest

from law_rag.reasoning.rules280_audit import Audit, diagnosis


def test_first_failure():
    a = Audit("q", "concept")
    assert a.test("materials", True)
    assert not a.test("discovery", False)
    with pytest.raises(ValueError):
        a.test("effect", True)
    log = dict(query="q", stop="unresolved", initial={})
    assert diagnosis(log, a.report()) == "no_candidates"
    log["initial"] = {"initial": {"candidates": 13}}
    assert diagnosis(log, a.report()) == "discovery"
    log["initial"]["application"] = {"stop": "binding"}
    assert diagnosis(log, a.report()) == "binding"
    with pytest.raises(ValueError):
        diagnosis(dict(log, query="x"), a.report())
