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


def test_exception_or_adverse_evidence():
    from types import SimpleNamespace as NS
    from unittest.mock import patch
    from law_rag.reasoning.rules280_apply import Application
    from law_rag.reasoning.integrated274_core import Query
    from law_rag.reasoning.integrated274_routes import plan
    from law_rag.reasoning.meaning_norm import proof

    day = "2019-01-01"
    t = dict(id="doc", hash="valid", day=day)
    app = Application(NS(day=day))

    def query(prefix):
        return Query(
            prefix + "피고인이 직접 선임한 변호인이 수임제한을 위반했더라도 소송절차는 무효이다.",
            day,
        )

    with patch("law_rag.reasoning.rules280_apply.extract", return_value={"representation": t}):
        q = query("특별한 사정이 없다면 ")
        assert app.search(query(""))[1]["first_failure"] == "exceptions"
        assert app.search(q)[0][0]["truth"] is False
        core = dict(
            paths=dict(primary=[proof(q.text, "contrary", True, [t])], application=[]),
            stop="",
            detail={},
        )
        extra = dict(
            paths=dict(guard=[], passage=[], opinion=[], statute=[]),
            detail=dict(routes=plan(q), blocked=[]),
        )
        assert app.decide(q, core, extra)[0]["state"] == "CONFLICT"
        assert len(core["paths"]["application"]) == 0
        assert not app.search(Query(q.text, day, context="추가 조건"))[0]
        with pytest.raises(ValueError):
            app.search(Query(q.text, "2020-01-01"))


def test_all_jury_conditions_individually_required():
    from law_rag.reasoning.rules280_apply import derive_effect
    from law_rag.reasoning.rules280_alignment import CLAUSES, Frame

    facts = tuple(k for k, _ in CLAUSES["jury"])

    def assess(fs):
        sources = {k: dict(day="2010-02-03", hash=k) for k in ("notice", "waiver")}
        return derive_effect(
            "jury", Frame(fs, "cured", True), sources, "2019-02-03", Audit("q", "jury")
        )

    assert assess(facts)[0]
    for i in range(len(facts)):
        assert not assess(facts[:i] + facts[i + 1 :])


def test_victim_declaration_direction():
    from law_rag.reasoning.rules280_alignment import align

    def assess(act):
        return align(
            "choice",
            "반의사불벌죄에서 의사능력이 있는 피해자는 단독으로 " + act + "를 할 수 있다.",
            Audit("q", "choice"),
        )

    assert assess("처벌불원의 의사표시")
    assert assess("처벌희망의사표시의 철회")
    assert assess("처벌을 희망하는 의사표시") is None
