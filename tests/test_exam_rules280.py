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


def test_source_cutoff_and_majority():
    from law_rag.reasoning.rules280_sources import Passage, witness
    from law_rag.reasoning.exam_live import digest

    def find(s, day="2020-01-01", altered=False):
        doc = dict(day="2019-01-01", ref="test", body="【이 유】" + s, issue="쟁점")
        p = Passage("id", digest(doc), "쟁점", ("사실", "효과"), "rule", True)
        if altered:
            doc["body"] += "!"
        return witness(p, doc, day)

    s = "사실과 효과. 이 판결에는 반대의견"
    assert find(s)["predicate"] == "rule"
    assert not find(s, "2018-01-01")
    assert not find(s, altered=True)
    assert not find("이 판결에는 반대의견 사실과 효과")
    assert not find("사실. 효과. 이 판결에는")
    assert not find("사실\n효과. 이 판결에는")


def test_whole_claim_alignment():
    from law_rag.reasoning.rules280_alignment import align

    def parse(s):
        return align("retainer", s, Audit("q", "retainer"))

    first = "특별한 사정이 없다면 "
    rest = "피고인이 직접 선임한 변호인이 수임제한을 위반했더라도 "
    yes = "공판절차는 무효이다."
    no = "공판절차는 무효라고 볼 수 없다."
    assert parse(first + rest + yes).sign
    assert not parse(rest + first + no).sign
    assert not parse(rest + first + first + yes)
    assert not parse(first + rest + "항상 " + no)
    assert not parse(first + rest + no + " 다만 예외가 있다.")
