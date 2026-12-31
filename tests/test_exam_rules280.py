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


def test_distinguish_concepts():
    from law_rag.reasoning.rules280_concepts import concepts, topic

    assert [c.name for c in concepts("소송행위능력과 행위능력, 의사능력")] == [
        "procedural",
        "civil",
        "understanding",
    ]
    assert topic("책임무능력과 당사자능력") == "standing"
    assert topic("책임능력과 소송능력") == ""
    assert topic("국민참여재판, 수임제한") == ""
