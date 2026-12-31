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


def test_missing_or_unreviewed_authority_cannot_be_used():
    from types import SimpleNamespace as NS
    from law_rag.reasoning.rules280_sources import extract

    tl = NS(held={"held"}, docs={})
    book = NS(tl=tl, day="2019-08-01")
    for doc, phase in (
        (None, "materials"),
        (dict(day="2018-02-01", ref="held"), "authority_review"),
        (dict(day="2018-02-01", ref="changed"), "passage"),
    ):
        if doc:
            tl.docs["p134309"] = doc
        a = Audit("q", "retainer")
        assert not extract(book, "retainer", a)
        assert a.report()["first_failure"] == phase


def test_controls_have_full_coverage_and_strict_direction():
    from tools.score_rules280 import controls
    from tools.probes_rules280 import probes, Query

    day = "2019-08-17"
    outputs = {Query(t, day).key: dict(value=v) for _, t, v in probes()}
    checks = controls(day, outputs)
    assert checks["rewrite"] == checks["opposite"] == checks["plain"] == {"pass": 7}
    assert checks["guard"] == {"pass": 11}
    k = next(iter(outputs))
    outputs[k]["value"] = False
    assert controls(day, outputs)["plain"]["unsafe"] == 1
    del outputs[k]
    with pytest.raises(ValueError):
        controls(day, outputs)


def test_score_rejects_stale_hashes_before_comparison(tmp_path, monkeypatch):
    from tools import score_rules280 as sc

    monkeypatch.setattr(sc, "key_marks", lambda *a: pytest.fail("unfrozen keys"))
    monkeypatch.setattr(sc, "batch", lambda *a: pytest.fail("unfrozen exam"))
    monkeypatch.setattr(sc, "LOCK", tmp_path / "registration")
    sc.persist(sc.LOCK, dict(version=280, role="development", code="stale"))
    sc.persist(tmp_path / "lock280", sc.read(sc.LOCK))
    with pytest.raises(ValueError, match="unregistered"):
        sc.score(tmp_path, tmp_path, tmp_path)


def test_each_missing_premise_blocks_proof():
    from law_rag.reasoning.rules280_apply import derive_effect
    from law_rag.reasoning.rules280_alignment import Frame
    from law_rag.reasoning.rules280_sources import SOURCES

    for name, facts, target, sign in [
        ("standing", ("incapable",), "possible", True),
        ("dismissal", ("charged_incapable",), "must_dismiss", False),
        ("retainer", ("chosen", "ordinary", "breach"), "void", False),
        ("choice", ("victim", "capable", "offence", "withdraw", "personally"), "alone", True),
        ("record", ("counsel", "advisory", "sent", "print"), "routine", False),
    ]:
        sources = {key: dict(day="2010-02-03", hash=key) for key in SOURCES[name]}

        def derive(fs, polarity):
            return derive_effect(
                name, Frame(fs, target, polarity), sources, "2019-02-03", Audit("q", name)
            )

        assert derive(facts, sign)[0] is True
        assert derive(facts, not sign)[0] is False
        for i in range(len(facts)):
            assert not derive(facts[:i] + facts[i + 1 :], sign)


def test_controls_end_to_end_with_stub_sources(monkeypatch):
    from law_rag.reasoning.rules280_apply import Application
    from law_rag.reasoning.rules280_sources import SOURCES
    from tools.probes_rules280 import challenge
    from tools.score_rules280 import controls
    from types import SimpleNamespace as NS

    day = "2019-04-01"

    def bound(book, name, audit):
        return {k: dict(id=k, hash=k, day=day) for k in SOURCES[name]}

    monkeypatch.setattr("law_rag.reasoning.rules280_apply.extract", bound)
    checks = controls(day, challenge(Application(NS(day=day))))
    assert sum(x["pass"] for x in checks.values()) == 32


def test_registered_independent_replay():
    from tools.run_rules280 import read, LOCK, DATA, code, digest, base

    lock = read(LOCK)
    result = read(DATA / "exam_rules280_scores.json")
    assert lock["code"] == code() and lock["inputs"] == read(base.LOCK)["inputs"]
    assert set(lock["predictions"]) == {"2019", "2020"} and lock["role"] == "development"
    assert result["lock"] == digest(lock) and result["baseline"] == digest(read(base.LOCK))
    assert result["transitions"] == dict(shared=146, added=4, lost=0, reversed=0)
    m = result["overall"]["280"]
    assert (m["questions"], m["answered"], m["correct"], m["claims"], m["confirmed"]) == (
        40,
        35,
        35,
        159,
        150,
    )
    assert sum(x["count"] for x in result["gaps"]) == 13
    for year in lock["predictions"]:
        groups = result["controls"][year]
        assert groups == {
            k: {"pass": 11 if k == "guard" else 7}
            for k in ("plain", "rewrite", "opposite", "guard")
        }
