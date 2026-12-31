import pytest
from law_rag.reasoning.cases286_events import moment, observe, event


def test_time_and_roles():
    assert moment("2017.2.하순경").precision == "하순"
    assert moment("2020년2월29일").day == 29
    assert observe("甲이 2019. 2. 29. 강취") is None
    s = "丙이 2016. 2. 하순경 丙의 승용차 안에서 丁에게 필로폰 약 0.7g을 교부하였다"
    assert event(s).actor == "丙" and event(s).other == "丁"
    assert event(s.replace("丁", "丙")) is None
    assert event(s + "고 진술하였다") is None


def clinic(date="2015. 3. 2.", hospital="Z병원", owner="丁"):
    before = "의사인 丙이 2015. 3. 2.부터 2016. 4. 2.까지 Z병원의 실제 운영자인 丁에게 월 200만 원을 받고 의사면허증을 대여하였다"
    after = f"의사인 丙은 의사면허가 없는 {owner}과 공모하여 병원을 丙명의로 개설하기로 하였다. 이에 따라 {owner}은 {date} 丙명의로 {hospital}을 개설하였다"
    return f"‘{before}’라는 공소사실을 ‘{after}’라는 내용으로 변경한 경우"


def test_relation_not_score():
    from law_rag.reasoning.cases286_compare import compare

    p = compare(clinic())
    assert p.timing == "shared_start" and "target" not in p.changed
    assert compare(clinic("2014. 1. 1.")).timing == "separate"
    assert "other" in compare(clinic(owner="乙")).changed
    assert "target" in compare(clinic(hospital="Y병원")).changed
    assert not compare(clinic() + " 단, 별건이다")
    assert not compare(clinic().replace("丙은", "甲은"))


def test_shared_course_requires_operator_clinic_and_period():
    from law_rag.reasoning.cases286_identity import grounds, compare

    assert grounds(compare(clinic()))[0] is True
    for s in (clinic(owner="乙"), clinic(hospital="X병원"), clinic(date="2017. 3. 2.")):
        assert grounds(compare(s)) is None


def test_no_partial_or_misbound_evidence():
    from law_rag.reasoning.cases286_evidence import complete, Formula, both, atom
    from law_rag.reasoning.integrated274_core import Query
    from law_rag.reasoning.integrated274_proof import validate

    q = Query("진술", "2016-02-03", context="공통 사실")
    form = Formula(both(atom("act"), atom("record")))
    unit = dict(id="s", hash="h", day="2015-01-01")
    a = ("act", False, [unit])
    b = ("record", True, [unit])
    assert not complete(q, "test", form, [a])
    assert not complete(q, "test", form, [a, b, ("act", True, [unit])])
    assert not complete(q, "test", form, [a, ("record", True, [])])
    p = complete(q, "test", form, [a, b])[0]
    assert p["truth"] is False
    validate(q, p)
    with pytest.raises(ValueError):
        validate(Query(q.text, q.day, context="다른 사실"), p)


def test_exclusion_and_shared_predicate():
    from law_rag.reasoning.cases286_scope import expand, leaves

    f = expand(
        "간이공판절차는 제1심 합의부에 대하여만 인정되고, 제1심 단독판사, 항소심 또는 상고심에서는 인정되지 않는다."
    )
    assert set(leaves(f.result)) == {"single", "panel", "appeal", "final"}
    values = dict(panel=True, single=False, appeal=False, final=False)
    assert f.result.evaluate(values) is True
    assert f.result.evaluate(dict(values, appeal=True)) is False
    assert not expand("간이공판절차는 항소심 또는 상고심 및 제1심 합의부에서는 인정되지 않는다.")
    assert not expand("간이공판절차는 제1심 합의부에 인정되고, 나머지는 예외이다.")


def test_no_short_circuit_on_only():
    from types import SimpleNamespace as NS
    from law_rag.reasoning.cases286_scope import scope
    from law_rag.reasoning.integrated274_core import Query

    day = "2019-04-01"

    def run(text):
        return scope(
            NS(day=day, law=lambda k, _: dict(id=k, day=day, hash="h")),
            Query("간이공판절차는 " + text, day),
        )

    paths, report = run("제1심 단독판사에 대하여만 인정된다.")
    assert not paths and set(report["missing"]) == {"appeal", "final"}
    assert run("제1심 단독판사 또는 제1심 합의부에서 인정된다.")[0][0]["truth"]


def test_analogy_requires_two_distinct_transactions():
    from law_rag.reasoning.cases286_identity import compare, grounds, SINGLE, SEPARATE

    a = "丙이 2015. 4. 9. 토지를 X에게 미등기 전매한 후 Y에게 근저당권을 설정해주고 5억 원의 이득을 취했다"
    b = "丙이 2015. 4. 9. 근저당권을 말소하여 소유권이전등기를 마쳐줄 의사나 능력이 없음에도 X를 기망하여 3억 원의 매매대금을 편취했다"

    def request(left, right):
        return compare(
            f"‘{left}’라는 배임죄의 공소사실로 기소하였다가 ‘{right}’라는 사기죄의 공소사실을 예비적으로 추가한 경우"
        )

    result = grounds(request(a, b))
    assert result[0] is False and set(result[2]) == {SINGLE, SEPARATE}
    assert not request(a.replace("Y", "X"), b)
    assert not grounds(request(a, b.replace("X", "Y")))
    assert not request(a, b.replace("기망하여", "기망하지 않고"))


def test_no_identity_override_for_unrelated_blocks(monkeypatch):
    from types import SimpleNamespace as NS
    from law_rag.reasoning.cases286_engine import Cases
    from law_rag.reasoning.integrated274_core import Query
    from law_rag.reasoning.meaning_norm import proof

    day = "2019-05-05"
    q = Query(clinic(), day, goal="공소장변경이 허용된다")
    app = Cases(NS(day=day))
    core = dict(paths=dict(application=[]), stop="identity", detail=dict(stop="identity"))
    extra = dict(paths={}, detail=dict(routes=["application"], blocked=[]))
    # No documents, no discharge.
    monkeypatch.setattr(app, "review", lambda q: ([], dict(reader="identity", stop="authority")))
    assert app.decide(q, core, extra)[0]["state"] == "UNKNOWN"
    p = proof(q.text, "charge_comparison", True, [dict(id="s", hash="h", day=day)])
    monkeypatch.setattr(app, "review", lambda q: ([p], dict(reader="identity", stop="proved")))
    assert app.decide(q, core, extra)[0]["state"] == "TRUE"
    for packet in (dict(core, stop="review"), dict(core, detail=dict(stop="conflict"))):
        assert app.decide(q, packet, extra)[0]["state"] == "UNKNOWN"
    assert core["stop"] == "identity" and not core["paths"]["application"]


def test_no_score_before_registration(tmp_path, monkeypatch):
    from tools import score_cases286 as sc

    monkeypatch.setattr(sc, "LOCK", tmp_path / "registration")
    monkeypatch.setattr(sc, "batch", lambda *a: pytest.fail("read exam too soon"))
    monkeypatch.setattr(sc, "key_marks", lambda *a: pytest.fail("read key too soon"))
    sc.persist(sc.LOCK, dict(version=286, role="development", code="stale"))
    sc.persist(tmp_path / "lock286", sc.read(sc.LOCK))
    with pytest.raises(ValueError, match="unregistered"):
        sc.score(tmp_path, tmp_path, tmp_path)


@pytest.mark.parametrize(
    "purpose,want",
    [
        ("", None),
        ("발언의 존재 자체를 증명하기 위해 ", False),
        ("진술 내용의 진실성을 증명하기 위해 ", True),
    ],
)
def test_purpose_does_not_follow_from_offence(monkeypatch, purpose, want):
    from types import SimpleNamespace as NS
    from law_rag.reasoning import cases286_evidence as evidence
    from law_rag.reasoning.integrated274_core import Query

    monkeypatch.setattr(evidence, "bind", lambda *_: evidence.Encounter("丁", "丙", "C", "context"))
    day = "2019-01-01"

    def unit(key):
        return dict(day=day, id=key, hash=key)

    monkeypatch.setattr(evidence, "source", lambda b, p: unit(p.key))
    book = NS(day=day, law=lambda k, _: unit(k))
    text = (
        "녹음파일에 담긴 丁의 진술을 "
        + purpose
        + "증거로 쓰려면 공판준비 또는 공판기일에서 丙의 진술에 따라 "
        "녹음파일에 있는 진술 내용이 丁이 진술한 대로 녹음된 것임이 증명되고 그 진술이 특히 신빙할 수 있는 상태하에서 행하여진 것임이 인정되어야 한다."
    )
    paths, report = evidence.evidence(book, Query(text, day, context="공통 사실"))
    if want is None:
        assert not paths and report["stop"] == "ambiguous_use"
    else:
        assert paths[0]["truth"] is want and len(paths[0]["derivation"]["trace"]) == 2


def test_registered_development_replay():
    from tools.run_cases286 import base, code, DATA, LOCK, digest, read

    lock = read(LOCK)
    baseline = read(base.LOCK)
    scores = read(DATA / "exam_cases286_scores.json")
    assert lock["code"] == code() and lock["inputs"] == baseline["inputs"]
    assert set(lock["predictions"]) == {"2019", "2020"} and lock["role"] == "development"
    assert scores["lock"] == digest(lock) and scores["baseline"] == digest(baseline)
    assert scores["transitions"] == dict(added=5, lost=0, reversed=0, shared=150)
    assert scores["variants"]["2019"] == {
        k: {"pass": n}
        for k, n in [("invariant", 20), ("guard", 33), ("explicit_purpose", 4), ("opposite", 1)]
    }
    m = scores["overall"]["286"]
    assert m["unresolved_per_question"] == {"0": 36, "1": 4}
    assert (m["correct"], m["answered"], m["confirmed"], m["claims"]) == (36, 36, 155, 159)
    assert m["agreement"]["compared"] == 151
