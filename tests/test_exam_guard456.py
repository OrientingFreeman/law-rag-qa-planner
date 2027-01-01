from dataclasses import replace
import pytest
from test_exam_effect438 import fixture, case, DAY, THEN
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.guard456_index import Reader, read, prove, digest, probes
from law_rag.reasoning.guard456_history import item, heading
from law_rag.reasoning.guard456_frame import frame, flags
from law_rag.reasoning.guard456_logic import compare
from law_rag.reasoning.guard456_authority import (
    scenario,
    fact_pattern,
    SENTENCE,
    OMISSION,
)
from tools import run_guard456 as run, score_guard456 as grade, gaps_guard456 as gaps

RULE = "신청이 접수된 경우에는 법원은 기일을 지정하여야 한다."
OTHER = "통지가 도달한 경우에는 "
PAIR = "포괄일죄의 관계에 있는 범행 일부에 관하여 약식명령이 확정된 경우에는 그 약식명령의 발령시를 기준으로 하여 그 전의 범행에 대하여는 면소의 판결을 하고 그 이후의 범행에 대해서만 일개의 범죄로 처벌하여야 한다."
OMIT = "최종변론시에 검사가 양형에 관한 의견진술을 하지 않은 경우에는 판결에 영향을 미친 법률위반에 해당한다."


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    assert len(run.ARMS) == len(set(run.ARMS)) == 20
    out = tmp_path / "guard456"
    out.mkdir()
    run.persist(out / "lock456", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


def index(s=RULE):
    return fixture(extra={"cpa.2.0": s}).idx


def test_condition_proof_and_replay():
    idx = index()
    reader = Reader(idx, True)
    q = Query(RULE.replace("경우에는", "경우,").replace("하여야", "해야"), DAY)
    state, f, rows, p = reader.evaluate(q)
    assert state == "proved" and p["truth"]
    validate(q, p)
    c = dict(proofs=[p], stop="proved", state="TRUE", review=False)
    assert gaps.signed_leaves(q, f, c) == {"duty.true": 1}
    with pytest.raises(ValueError):
        gaps.signed_leaves(q, f, dict(c, state="FALSE"))
    with pytest.raises(ValueError):
        prove(idx, q, f, [("bound", False, *rows[0][2:])])
    with pytest.raises(ValueError):
        reader.evaluate(replace(q, day=THEN))
    for field in ("topic", "context", "goal", "hold"):
        assert reader.evaluate(replace(q, **{field: "제한"}))[0] == "scope"
    assert (
        reader.evaluate(Query(RULE.replace("하여야 한다", "할 필요가 없다"), DAY))[-1][
            "truth"
        ]
        is False
    )


def test_probes():
    idx = index()
    idx.generic456 = Reader(idx, True)
    results = probes(idx)["counts"]
    assert results["same.matched"] >= 1
    for name in ("removed", "only", "even", "exception", "time", "actor"):
        assert results[name + ".held"] >= 1 and not results[name + ".matched"]


@pytest.mark.parametrize(
    "old,new",
    [
        ("접수된", "접수되지 않은"),
        ("법원", "검사"),
        ("신청", "청구"),
        ("경우에는", "경우에도"),
        ("경우에는", "경우에만"),
        ("지정하여야 한다", "지정할 수 있다"),
        ("법원은", "법원은 즉시"),
        ("신청이 접수된 경우에는", ""),
        ("한다.", "한다. 다만, 특별한 경우는 제외한다."),
    ],
)
def test_mutations(old, new):
    assert Reader(index()).evaluate(Query(RULE.replace(old, new), DAY))[-1] is None


def test_two_guards():
    s = OTHER + RULE
    assert "nested" in flags(frame(s))
    reader = Reader(index(s))
    assert reader.evaluate(Query(s, DAY))[-1]["truth"]
    for t in (
        RULE,
        RULE.replace("법원은", OTHER + "법원은"),
        s.replace("통지가", "청구가"),
    ):
        assert reader.evaluate(Query(t, DAY))[-1] is None
    x = read(RULE.replace("경우에는", "경우에도")).effects[0]
    assert compare(x, replace(x, positive=False)) == ("restriction", None)


def test_contradictory_sources():
    idx = fixture(
        extra={
            "cpa.2.0": RULE,
            "cpa.3.0": RULE.replace("하여야 한다", "할 필요가 없다"),
        }
    ).idx
    assert Reader(idx).evaluate(Query(RULE, DAY))[0] == "conflict"


def test_cutoff(monkeypatch):
    from law_rag.reasoning import guard456_index as impl

    a, b = read(PAIR).effects
    assert (a.action, b.action) == ("prior_dismissal", "later_only_single")
    assert compare(a, read(PAIR.replace("발령시", "확정시")).effects[0])[1] is None
    assert not read(PAIR.replace("그 이후의 범행", "그 이후의 사건"))
    calls = []

    def missing(idx, kind, x, scoped):
        calls.append(x)
        return (
            ("bound", True, (), ()) if x == a else ("restriction", None, (), ())
        ), {}

    monkeypatch.setattr(impl, "lookup", missing)
    assert Reader(index()).evaluate(Query(PAIR, DAY))[-1] is None
    assert calls == [a, b]
    assert Reader(index(), True).evaluate(Query(PAIR, DAY))[0] == "unsupported"


@pytest.mark.parametrize(
    "d", ["2016.2.30", "2018.1.1", "2003.1.2, 2002.1.1", "2005.1.1, 2005.1.1", "2002.3"]
)
def test_invalid_amendment(d):
    assert not heading(f"다음과 같다. <개정 {d}>", DAY)


def test_amendment_preserves_offsets():
    raw = "대상은 다음과 같다. <개정 2003.1.2, 2004.5.2> 1. 절차상 위반 2. 다른 사유"
    idx = index(raw)
    key = "2.0"
    row = idx.laws["cpa"][0].rows[key]
    row["items"] = True
    u = item(idx, key, "1", THEN)
    assert raw[slice(*u["span"])].strip() == "1. 절차상 위반"
    old = replace(
        idx.laws["cpa"][0],
        day="2005-01-01",
        source="older",
        rows={key: dict(row, text=raw.replace(" <개정 2003.1.2, 2004.5.2>", ""))},
    )
    idx.laws["cpa"].append(old)
    assert item(idx, key, "1", old.day)
    old.rows[key]["text"] = raw.replace("절차상", "실체상")
    assert not item(idx, key, "1", old.day)


def test_omission_requires_opportunity():
    assert scenario(read(OMIT).effects[0]) == "opportunity"
    for t in ("변호인이", "법원이"):
        assert not scenario(read(OMIT.replace("검사가", t)).effects[0])
    issue = SENTENCE + "(소극)및검사의구형에법원이구속되는지여부(소극)"
    end = ",검사의구형은양형에관한의견진술에불과하여법원이그의견에구속된다고할수없다"
    check = fact_pattern(
        "opportunity", issue, OMISSION + end, "형사소송법제302조,제383조제1호"
    )
    reason = (
        "원심제1회공판기일에서작성된공판조서를보면,그기일에원심재판장은피고인신문과증거조사가종료되었음을선언한후검사에게의견진술의기회를주었음이명백한바,이러한경우"
        + OMISSION
        + "(대법원2000.1.1.선고2000도1판결참조)"
        + end
    )
    assert check(reason)
    assert not check(reason.replace("주었음", "주지않았음"))
    assert not fact_pattern("opportunity", issue, OMISSION + end, "형사소송법제302조")


def test_hold_survives_matching_note():
    doc = case(RULE.rstrip("."))
    idx = fixture(doc).idx
    reader = Reader(idx)
    assert reader.evaluate(Query(RULE, DAY))[-1]
    idx.book.tl.held.add(doc["ref"])
    assert reader.evaluate(Query(RULE, DAY))[-1] is None


def test_narrow_case_cannot_establish_inverse(monkeypatch):
    from law_rag.reasoning import guard456_authority as authority

    # Isolate directionality from the exact text and history checks.
    doc = case(
        "개별 사건에서의 판단", issue="검사의 양형 의견", articles="형사소송법 제302조"
    )
    idx = fixture(doc).idx
    h = idx.sections.rank(doc["summary"], frozenset())[0]
    monkeypatch.setattr(authority, "fact_pattern", lambda kind, *args: lambda s: True)
    monkeypatch.setattr(authority, "passage", lambda *args: {"id": "p0"})
    monkeypatch.setattr(
        authority, "validate_refs", lambda *args: ("verified", ({"id": "cpa.302.0"},))
    )
    leaf = read(OMIT).effects[0]
    assert authority.check(idx, h, leaf, True)[:2] == ("opportunity", False)
    assert authority.check(idx, h, leaf, False) == authority.NO
    assert authority.check(idx, h, replace(leaf, positive=False), True) == (
        "narrower_facts",
        None,
        (),
    )
    monkeypatch.setattr(authority, "passage", lambda *args: None)
    assert authority.check(idx, h, leaf, True) == authority.BLOCK


def test_separate_acts_require_both_acts_and_final_order():
    sequence = "회사의 대표이사가 업무상 보관하던 회사 자금을 빼돌려 횡령한 다음 "
    transfer = "그 중 일부를 더 많은 납품계약을 체결할 수 있도록 해달라는 취지의 청탁과 함께 배임증재에 공여한 경우 "
    final = "업무상 횡령에 대한 약식명령이 확정된 경우에는 "
    effect = "그 기판력은 배임증재의 점에도 미친다."
    combined = sequence + transfer + final + effect
    assert scenario(read(combined).effects[0]) == "separate_acts"
    for mutant in (
        transfer + final + effect,
        sequence + transfer + effect,
        combined.replace("확정된", "청구된"),
        combined.replace("일부", "전부"),
        final + sequence + transfer + effect,
    ):
        f = read(mutant)
        assert not f or scenario(f.effects[0]) is None


def test_timeline_layout_and_veto():
    from law_rag.reasoning.guard456_history import timeline_fields
    from law_rag.reasoning.guard456_authority import check
    from law_rag.reasoning.gap390_retrieve import Hit

    issue = "[1] 피의자신문조서 [2] 성립의 진정 [3] 포괄일죄의 관계에 있는 범행 일부에 관하여 약식명령이 확정된 경우 면소판결의 대상"
    summary = "[1] 조서의 내용 [2] 조서의 진정 [3] " + PAIR
    d = case(summary, issue, "형사소송법 제312조 제1항, 제326조")
    hit = Hit("p0", "summary", 3, digest(PAIR), 1, False)
    assert timeline_fields(d, hit)["summary"].raw == PAIR
    assert not timeline_fields(dict(d, articles=d["articles"] + ", 제325조"), hit)
    assert not timeline_fields(
        dict(d, summary=summary.replace("조서의 내용", "면소")), hit
    )
    assert not timeline_fields(d, replace(hit, number=1))
    with pytest.raises(ValueError):
        timeline_fields(d, replace(hit, stamp=digest("변경")))
    idx = fixture(d).idx
    idx.book.tl.held.add(d["ref"])
    for x in read(PAIR).effects:
        assert check(idx, hit, x, True) == ("review", None, ())
