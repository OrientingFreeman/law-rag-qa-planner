from copy import deepcopy
from dataclasses import replace
import pytest
from test_exam_effect438 import fixture, case, DAY, THEN
from law_rag.reasoning import issue486_index as engine, issue486_sources as sources
from law_rag.reasoning.issue486_index import read, Reader, prove, digest
from law_rag.reasoning.issue486_evidence import SUBMIT, WRITING, document
from law_rag.reasoning.issue486_history import disposal
from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.gap390_retrieve import Hit
from tools import run_issue486 as run, score_issue486 as grade, gaps_issue486 as gaps

AUTH = "검사가 피고인의 자필진술서를 유죄의 증거로 제출하는 경우에는 그 진술서의 성립의 진정에 관한 증명은 자유로운 증명의 대상이며 입증책임은 검사에게 있다."
INPUT = "주취정도를 계산하기 위하여 위드마크 공식을 사용하는 경우 그 전제사실의 입증은 자유로운 증명의 대상이고 입증책임은 검사에게 있다."
FORFEIT = "몰수·추징사유의 입증은 자유로운 증명의 대상이며 거증책임은 검사에게 있다."
LATE = "공소장일본주의에 위배된 공소제기의 경우 피고인 측에서 아무런 이의제기가 없고 법원 역시 그대로 공판절차를 진행한 결과 증거조사절차가 마무리되어 법관의 심증형성이 이루어진 단계에서는 공소장일본주의 위배를 주장하여 이미 진행된 소송절차의 효력을 다툴 수 있다."
MOTIVE = "피고인의 직접적인 범죄동기가 아닌 동기를 공소장에 기재하는 것만으로는 공소장일본주의에 위배되지 않는다."
PERSON = "피고인의 특정을 위한 경우에도 상습범이나 누범 요건과 무관하게 피고인의 전과 등 범죄전력을 공소장에 기재하는 것은 공소장일본주의에 위반된다."
LAWS = {**SUBMIT, **WRITING}


@pytest.mark.parametrize(
    "s",
    [
        AUTH.replace("검사가", "변호인이"),
        AUTH.replace("자필", "녹취"),
        AUTH.replace("진정", "진실"),
        AUTH.replace("유죄", "무죄"),
        INPUT.replace("전제사실", "결과"),
        FORFEIT.replace("몰수", "특별법상 몰수"),
        LATE.replace("없고", "있고"),
        LATE.replace("마무리되어", "시작되어"),
        LATE.replace("심증형성이 이루어진", "심증형성 전"),
        MOTIVE.replace("것만으로는", "것은 언제나"),
        PERSON.replace("특정을", "비방을"),
        "원칙적으로 " + AUTH,
        "다만, " + MOTIVE,
    ],
)
def test_scope(s):
    assert not read(s)


def test_legal_object_and_stage():
    assert read(AUTH).kind == "authorship"
    assert read(AUTH.replace("성립의 진정", "특신상태")).kind == "trust"
    assert read(INPUT).effects[0].basis != read(FORFEIT).effects[0].basis
    a = read(LATE).effects[0]
    b = read(
        LATE.replace(
            "그대로", "범죄사실의 실체를 파악하는 데 지장이 없다고 판단하여 그대로"
        )
    ).effects[0]
    assert a.basis[1] == "continued" and b.basis[1] == "express"
    assert read(PERSON).effects[0].value == "yes"


@pytest.mark.parametrize(
    "s,signs",
    [
        (AUTH, [True, True]),
        (AUTH.replace("검사에게", "피고인에게"), [True, False]),
        (AUTH.replace("자유로운", "엄격한"), [False, True]),
    ],
)
def test_both_proofs_are_necessary(s, signs):
    idx = fixture(extra=LAWS).idx
    q = Query(s, DAY)
    state, f, rows, p = Reader(idx, True).evaluate(q)
    assert state == "proved" and [r[1] for r in rows] == signs
    assert p["truth"] == all(signs)
    row = dict(
        review=False, state="TRUE" if all(signs) else "FALSE", stop="proved", proofs=[p]
    )
    assert sum(gaps.signed_leaves(q, f, row).values()) == 2
    with pytest.raises(ValueError):
        prove(idx, q, f, rows[::-1])
    with pytest.raises(ValueError):
        prove(idx, replace(q, context="예외"), f, rows)
    copy = deepcopy(row)
    copy["proofs"][0]["trace"][0]["hash"] = "changed"
    with pytest.raises(ValueError):
        gaps.signed_leaves(q, f, copy)


def test_edition_and_role_changes():
    q = Query(AUTH, DAY)
    for k in LAWS:
        for mode in ("omit", "flag", "change"):
            assert not Reader(fixture(extra=LAWS, **{mode: k}).idx).evaluate(q)[-1]
    idx = fixture(extra=LAWS).idx
    x = read(AUTH).effects[1]
    assert not document(idx, replace(x, basis=("admissibility", "피고인")))[2]
    with pytest.raises(ValueError):
        Reader(idx).evaluate(replace(q, day=THEN))
    for day in (THEN, "2021-01-01"):
        idx.book.day = day
        assert Reader(idx).evaluate(replace(q, day=day))[0] == "outside_edition"


def test_no_short_circuit(monkeypatch):
    idx = fixture().idx
    q = Query(INPUT, DAY)
    checked = []

    def support(idx, x, hits, generic):
        checked.append(x.action)
        if x.action == "bearer":
            return [sources.NO]
        return [
            ("negative", False, ({"id": "mock", "day": DAY, "hash": digest(x.action)},))
        ]

    monkeypatch.setattr(engine, "support", support)
    state, _, _, p = Reader(idx).evaluate(q)
    assert state == "partial" and not p and checked == ["standard", "bearer"]
    monkeypatch.setattr(
        engine,
        "support",
        lambda *a: [("r", sign, ({"id": "mock"},)) for sign in (False, True)],
    )
    assert Reader(idx).evaluate(q)[0] == "conflict"


def test_full_disposal_history():
    idx = fixture().idx

    def edition(day, media):
        rows = {
            "48.1": {},
            "48.2": {},
            "48.3": {
                "text": "문서, 도화"
                + media
                + " 또는 유가증권의 일부가 몰수에 해당하는 때에는 그 부분을 폐기한다."
            },
        }
        return Edition("criminal", day, day, rows)

    old = edition("1988-12-31", "")
    new = edition("1996-07-01", ", 전자기록등 특수매체기록")
    idx.laws["criminal"] = [old, new]
    since = "1991-01-01"
    assert disposal(idx, since)["scope"] == "disposal_context_only"
    for invalid in (
        [new],
        [old, replace(new, partial=True)],
        [old, edition(new.day, "")],
        [old, replace(new, rows=dict(new.rows, **{"48.4": {}}))],
    ):
        idx.laws["criminal"] = invalid
        assert not disposal(idx, since)


def test_majority_pin_and_corroboration(monkeypatch):
    d = case("다수의견과 반대의견", ref="2009도7436")
    idx = fixture(d).idx
    x = read(MOTIVE).effects[0]
    h = Hit("p0", "issue", 1, digest(d["issue"]), 1, False)
    assert not sources.majority(idx, h, x)
    monkeypatch.setattr(sources, "majority", lambda *a: ({"id": "majority"},))
    monkeypatch.setattr(idx.sections, "rank", lambda *a: [h])
    assert sources.indictment(idx, read(LATE).effects[0], [h]) == sources.BLOCK
    y = read(PERSON).effects[0]
    assert sources.indictment(idx, y, [h])[1] is False
    assert sources.indictment(idx, replace(y, value="no"), [h]) == sources.NO
    assert sources.indictment(idx, x, [h])[1] is True
    with pytest.raises(ValueError, match="majority"):
        gaps.validate_sources(
            x, [dict(document="bad", ref="2009도7436", opinion="dissent")], set()
        )


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    assert len(run.ARMS) == len(set(run.ARMS)) == 30
    out = tmp_path / "issue486"
    out.mkdir()
    run.persist(out / "lock486", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


def test_independent_replay_anchor():
    with pytest.raises(ValueError, match="different original"):
        gaps.analyze([], {}, {"prior": "changed"}, {})
    with pytest.raises(ValueError, match="different prior"):
        gaps.analyze([], {"prior": "changed"}, {"prior": digest({})}, {})
    before = [
        dict(claim="a", group=0, pending=True),
        dict(claim="b", group=0, pending=True),
    ]
    after = [dict(x, pending=False) for x in before]
    assert gaps.transitions(before, after, 1) == {"2->0": 1}
    with pytest.raises(ValueError):
        gaps.transitions(before, after[::-1], 1)


def test_sensitivity_counts_whole_questions():
    p = dict(trace=[dict(id="doctrine.proponent")])
    assert gaps.dependencies(read(AUTH), [p]) == {"secondary"}
    assert not gaps.dependencies(read(AUTH), [p, p])
    assert gaps.dependencies(read(LATE), [dict(trace=[])]) == {"implicit_premise"}
    report = gaps.sensitivity(4, {1: ["missing"]}, {"either": [0, 0, 1]})
    assert report["either"] == dict(withheld_claims=3, completed=2)


def test_statute_is_independent_of_judgments():
    q = Query(sources.RULE["rules.118.2"], DAY)
    reader = Reader(fixture(extra=sources.RULE).idx, True)
    assert reader.evaluate(q)[-1]["truth"]
    assert not reader.evaluate(
        replace(q, text=q.text.replace("하여서는아니된다", "할수있다"))
    )[-1]["truth"]
    assert not Reader(fixture(extra=sources.RULE, flag="rules.118.2").idx).evaluate(q)[
        -1
    ]


@pytest.mark.parametrize(
    "day,amended", [("2016-05-28", False), ("2016-05-29", True), ("2020-01-01", True)]
)
def test_handwritten_only_across_amendment(day, amended):
    from law_rag.reasoning.issue486_evidence import AMENDED

    for version in (WRITING, AMENDED):
        idx = fixture(extra={**SUBMIT, **version}).idx
        idx.book.day = day
        state, *_ = Reader(idx).evaluate(Query(AUTH, day))
        assert state == ("proved" if amended == (version is AMENDED) else "restriction")
        assert not read(AUTH.replace("자필진술서", "전자기록"))
        assert not read(AUTH.replace("진정에 관한", "진정을 부인하는 경우"))


def test_separate_opinion_cannot_supply_majority_elements(monkeypatch):
    from types import SimpleNamespace as NS

    d = case("검증용", ref="2009도7436")
    lines = ["빈 문단"] * 60
    lines[21] = " ".join(sources.CUES["motive"])
    lines[22] = (
        "예단을 생기게 하여 장애가 될 수 있는지 여부 심증형성이 이루어진 단계 소송절차의 효력을 다툴 수는 없"
    )
    lines[45] = "별개의견"
    lines[59] = "반대의견"
    d["body"] = "\n".join(lines)
    h = Hit("p0", "issue", 1, digest(d["issue"]), 1, False)
    idx = fixture(d).idx
    x = read(MOTIVE).effects[0]
    note = "당해 사건에서 구체적으로 판단하여야 한다 심증형성이 이루어진 단계"
    sep = "[대법관 이홍훈의 별개의견]"
    field = NS(raw="[다수의견]" + note + sep, stamp="stamp")
    monkeypatch.setattr(
        sources,
        "numbered",
        lambda *a: dict(summary=field, articles=NS(raw="예시", stamp="s")),
    )
    monkeypatch.setattr(sources, "verify", lambda *a: ("verified", ({"id": "test"},)))
    monkeypatch.setattr(sources, "PIN", digest(d))
    proof = sources.majority(idx, h, x)
    assert proof[0]["opinion"] == "majority"
    assert [d["body"][slice(*r["span"])] for r in proof[0]["reasons"]] == lines[21:23]
    idx.book.alerts["p0"] = ["review"]
    assert not sources.majority(idx, h, x)
    del idx.book.alerts["p0"]
    idx.supplement.held.add(d["ref"])
    assert not sources.majority(idx, h, x)
    idx.supplement.held.clear()
    field.raw = "[다수의견]" + sep + note
    assert not sources.majority(idx, h, x)
    field.raw = "[다수의견]" + note + sep
    lines[21], lines[46] = lines[46], lines[21]
    d["body"] = "\n".join(lines)
    monkeypatch.setattr(sources, "PIN", digest(d))
    assert not sources.majority(idx, h, x)
