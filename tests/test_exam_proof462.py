from dataclasses import replace
import pytest
from test_exam_effect438 import fixture, case, DAY, THEN
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.proof462_index import Reader, read, prove, digest
from law_rag.reasoning.proof462_forms import terminal, compare, Claim
from law_rag.reasoning.proof462_burden import burden
from law_rag.reasoning.proof462_corroboration import corroboration
from law_rag.reasoning import (
    proof462_authority as authority,
    proof462_history as history,
)
from tools import run_proof462 as run, score_proof462 as grade, gaps_proof462 as gaps

RULE = "신청이 접수된 경우에는 법원은 기각 결정을 내려야 한다."
TRUST = "검사가 피고인의 자필진술서를 유죄의 증거로 제출하는 경우에는 그 진술서의 특신상태에 관한 입증은 자유로운 증명의 대상이며 입증책임은 검사에게 있다."
INPUTS = "주취정도를 계산하기 위하여 위드마크 공식을 사용하는 경우 그 전제사실에 대한 증명은 엄격한 증명의 대상이고 거증책임은 검사에게 있다."
BUYER = "피고인이 금반지를 편취했다고 자백한 경우 피고인으로부터 그 금반지를 매입했다는 참고인의 진술이 제출된 경우에는 피고인의 자백에 대한 보강증거가 될 수 있다."
ABSENCE = "피고인이 간통사실을 자백한 경우 그 범행 일시경에 가출과 외박이 잦아 의심을 하게 되었다는 남편의 진술조서가 제출된 경우에는 피고인의 자백에 대한 보강증거가 될 수 있다."
MOTIVE = "피고인이 주거침입사실을 자백한 경우 주거침입행위의 동기에 관한 참고인의 전문진술이 제출된 경우에는 피고인의 자백에 대한 보강증거가 될 수 없다."


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    assert len(run.ARMS) == len(set(run.ARMS)) == 22
    out = tmp_path / "proof462"
    out.mkdir()
    run.persist(out / "lock462", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


def index():
    return fixture(extra={"cpa.2.0": RULE}).idx


def test_conditional_replay():
    idx = index()
    reader = Reader(idx, True)
    q = Query(RULE.replace("경우에는", "경우,").replace("내려야", "해야"), DAY)
    state, f, rows, p = reader.evaluate(q)
    assert state == "proved" and p["truth"]
    validate(q, p)
    c = dict(proofs=[p], stop="proved", state="TRUE", review=False)
    assert gaps.signed_leaves(q, f, c) == {"decision_duty.true": 1}
    with pytest.raises(ValueError):
        gaps.signed_leaves(q, f, dict(c, state="FALSE"))
    with pytest.raises(ValueError):
        prove(idx, q, f, [("bound", False, *rows[0][2:])])
    with pytest.raises(ValueError):
        reader.evaluate(replace(q, day=THEN))
    for field in ("topic", "context", "goal", "hold"):
        assert reader.evaluate(replace(q, **{field: "제한"}))[0] == "scope"
    assert (
        reader.evaluate(Query(RULE.replace("내려야 한다", "할 필요가 없다"), DAY))[-1][
            "truth"
        ]
        is False
    )


@pytest.mark.parametrize(
    "old,new",
    [
        ("접수된", "접수되지 않은"),
        ("신청", "청구"),
        ("법원", "검사"),
        ("기각", "인용"),
        ("경우에는", "경우에도"),
        ("경우에는", "경우에만"),
        ("내려야 한다", "할 수 있다"),
        ("법원은", "법원은 즉시"),
        ("신청이 접수된 경우에는", ""),
        ("한다.", "한다. 다만, 특별한 경우는 제외한다."),
    ],
)
def test_mutations(old, new):
    assert not Reader(index()).evaluate(Query(RULE.replace(old, new), DAY))[-1]


def test_limit_and_polarity():
    s = "신청이 접수된 경우에도 변경이 허용된다."
    x = terminal(s).effects[0]
    y = terminal(s.replace("허용된다", "허용되지 아니한다")).effects[0]
    assert compare(x, y) == ("restriction", None)
    assert not terminal(s.replace("변경이", "신청이 허용되고 변경이"))
    assert not terminal(s.replace("신청이", "청구 또는 신청이"))


def test_conflict():
    idx = fixture(
        extra={
            "cpa.2.0": RULE,
            "cpa.3.0": RULE.replace("내려야 한다", "할 필요가 없다"),
        }
    ).idx
    assert Reader(idx).evaluate(Query(RULE, DAY))[0] == "conflict"


def test_distinct_subject():
    a, b = burden(TRUST).effects
    assert (a.action, b.action) == ("standard", "bearer")
    assert a.subject == b.subject == "trust"
    changed = burden(TRUST.replace("특신상태", "성립의 진정"))
    assert all(x.subject == "authorship" for x in changed.effects)
    assert not burden(TRUST.replace("검사가", "변호인이"))
    assert not burden("원칙적으로 " + TRUST)
    assert burden(TRUST.replace("입증책임", "거증책임")) == burden(TRUST)
    assert not Reader(index(), True).evaluate(Query(TRUST, DAY))[-1]


def test_independent_proof_even_when_first_false(monkeypatch):
    from law_rag.reasoning import proof462_index as impl

    a, b = read(INPUTS).effects
    assert authority.conclusion(b, "", "") is None
    calls = []

    def lookup(idx, kind, x, scoped):
        calls.append(x.action)
        return (
            ("bound", False, (), ()) if x == a else ("unallocated", None, (), ())
        ), {}

    monkeypatch.setattr(impl, "lookup", lookup)
    state, _, _, proof = Reader(index()).evaluate(Query(INPUTS, DAY))
    assert calls == ["standard", "bearer"] and state == "partial" and not proof


def test_public_interest_quote_guard():
    prefix = "형법 제310조에 따라 행위자가 주장하는 사실이 진실로서 오로지 공공의 이익에 관한 것이라는 점"
    single = prefix + "의 증명책임은 행위자에게 있다."
    assert burden(single).effects[0].subject == "public_interest"
    assert not burden(single.replace("310", "307"))
    assert not burden(single.replace("공공", "개인"))
    assert not burden(single.replace("오로지", "주로"))


@pytest.mark.parametrize(
    "text,subject",
    [(BUYER, "property_trace"), (ABSENCE, "observed_absence"), (MOTIVE, "motive_only")],
)
def test_possible_not_sufficient(text, subject):
    (leaf,) = corroboration(text).effects
    assert leaf.subject == subject
    assert leaf.value == ("no" if subject == "motive_only" else "yes")
    assert not corroboration(text.split("보강증거")[0] + "보강증거로 충분하다.")
    assert not corroboration("다만, " + text)
    assert not corroboration(text.replace("피고인이", "참고인이"))


@pytest.mark.parametrize(
    "t",
    [
        BUYER.replace("피고인으로부터", "제삼자로부터"),
        BUYER.replace("그 금반지", "그 반지"),
        BUYER.replace("금반지", "시계", 1),
        ABSENCE.replace("범행 일시경", "범행 3년 전"),
        ABSENCE.replace("남편", "지인"),
        MOTIVE.replace("동기", "목격"),
        MOTIVE.replace("전문진술", "직접진술"),
    ],
)
def test_unaligned_facts(t):
    assert not corroboration(t)
    assert not Reader(index()).evaluate(Query(t, DAY))[-1]


def test_changed_or_held_document():
    doc = case(RULE.rstrip("."), ref="85도1838")
    idx = fixture(doc).idx
    h = idx.sections.rank(RULE, frozenset())[0]
    leaf = read(BUYER).effects[0]
    assert authority.check(idx, replace(h, number=2), leaf, True) == authority.BLOCK
    idx.book.tl.held.add(doc["ref"])
    assert authority.check(idx, h, leaf, True) == ("review", None, ())


def test_exact_transition():
    idx = index()
    v = idx.laws["cpa"][0]
    text = history.expected(THEN, "307.0")
    v.rows["307.0"] = dict(text=text)
    new = replace(v, day="2007-12-21", source="later", rows={"307.1": dict(text=text)})
    idx.laws["cpa"].append(new)
    idx.book.current["rows"]["cpa.307.1"] = new.rows["307.1"]
    assert history.projection(idx, "307.0", THEN)["id"] == "cpa.307.1"
    v.rows["307.0"]["caution"] = True
    assert not history.projection(idx, "307.0", THEN)
    v.rows["307.0"] = dict(text=text + "변경")
    assert not history.projection(idx, "307.0", THEN)


def test_historical_context_only(monkeypatch):
    idx = index()
    v = replace(
        idx.laws["cpa"][0],
        law="criminal",
        day="1975-03-25",
        rows={"241.1": dict(text="x"), "241.2": dict(text="y")},
    )
    idx.laws["criminal"] = [v]
    idx.book.day = "2014-01-01"
    since = "1983-05-10"
    assert not history.historical_context(idx, since)
    pin = digest(
        [(v.day, v.source, v.partial, digest(v.rows["241.1"]), digest(v.rows["241.2"]))]
    )
    monkeypatch.setattr(history, "HISTORY_241", pin)
    assert len(history.historical_context(idx, since)) == 2
    idx.book.day = "2015-02-26"
    assert not history.historical_context(idx, since)


def test_paired_holding_with_two_signed_leaves(monkeypatch):
    from law_rag.reasoning.gap390_retrieve import Hit

    doc = case(
        "특신상태는 검사가 그 존재를 밝혀야 하며 자유로운 증명으로 족하다",
        issue="자필진술서의 특신상태",
        articles="형사소송법 제364조",
    )
    idx = fixture(doc).idx
    spec = (doc["ref"], 0, 0, ("특신상태", "자유로운증명"), digest(doc))
    monkeypatch.setitem(authority.SOURCES, "trust", spec)
    hit = Hit("p0", "summary", 0, digest(doc["summary"]), 10, False)
    monkeypatch.setattr(idx.sections, "rank", lambda *args: [hit])
    q = Query(TRUST.replace("검사에게", "피고인에게"), DAY)
    state, f, rows, p = Reader(idx).evaluate(q)
    assert state == "proved" and not p["truth"]
    assert [r[1] for r in rows] == [True, False]
    assert len(p["derivation"]["trace"]) == 2
    assert gaps.signed_leaves(
        q, f, dict(proofs=[p], stop="proved", state="FALSE", review=False)
    ) == {"standard.true": 1, "bearer.false": 1}
    assert not Reader(idx, True).evaluate(q)[-1]
    doc["body"] += " 다만, 예외가 있다."
    assert Reader(idx).evaluate(q)[0] == "restriction"


def test_actor_particle_and_document_scope():
    prefix = "형법 제310조에 따라 피고인이 주장하는 사실이 진실로서 오로지 공공의 이익에 관한 것이라는 점"
    assert burden(prefix + "의 입증책임은 피고인에게 있다.")
    assert not burden(
        prefix.replace("피고인이", "행위자이") + "의 입증책임은 피고인에게 있다."
    )
    assert not corroboration(BUYER.replace("피고인이", "피고인가"))
    assert not burden(TRUST.replace("특신상태", "특신상태 및 진정성립"))
    assert not burden(INPUTS.replace("전제사실", "계산 결과"))


def test_no_unreviewed_transition():
    idx = index()
    v = replace(
        idx.laws["cpa"][0],
        law="criminal",
        day="1988-12-31",
        rows={"319.1": dict(text=history.expected("1988-12-31", "319.1"))},
    )
    w = replace(
        v,
        day="1996-07-01",
        source="second",
        rows={"319.1": dict(text=history.expected("1996-07-01", "319.1"))},
    )
    idx.laws["criminal"] = [v, w]
    assert history.projection(idx, "319.1", "1990-12-07")
    w.rows["319.1"]["text"] = w.rows["319.1"]["text"].replace("침입", "퇴거")
    assert not history.projection(idx, "319.1", "1990-12-07")


def test_diagnosis_counts_first_rejection():
    from law_rag.reasoning.guard456_frame import frame

    assert (
        gaps.terminal_stop(frame("신청이 접수된 경우에는 법원은 판단을 보류한다."))
        == "unknown_ending"
    )
    assert (
        gaps.terminal_stop(frame("신청 또는 청구가 접수된 경우에는 결정이 허용된다."))
        == "joined_or_alternative"
    )
    assert (
        gaps.terminal_stop(frame("신청이 접수된 경우에는 반드시 결정이 허용된다."))
        == "excluded_or_exception"
    )
    with pytest.raises(ValueError):
        gaps.terminal_stop(frame(RULE))
