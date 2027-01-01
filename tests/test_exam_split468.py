from dataclasses import replace
import pytest
from test_exam_effect438 import fixture, case, DAY, THEN
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.split468_index import Reader, read, prove, digest
from law_rag.reasoning.split468_scope import inspect
from law_rag.reasoning.split468_parse import REACH
from law_rag.reasoning import split468_sources as sources
from tools import run_split468 as run, score_split468 as grade, gaps_split468 as gaps

NOTICE = "형을 선고하는 경우에는 재판장은 피고인에게 상소할 기간과 상소할 법원을 고지하여야 한다."
SHORT = "형을 선고하는 경우에 재판장은 상소기간뿐만 아니라 상소할 법원을 피고인에게 고지해야 한다."
PUBLIC = "공판의 공개에 관한 규정에 위반한 때에는 항소이유 또는 상고이유가 된다."
CUSTODY = "약식명령에 대한 정식재판청구가 제기된 경우에는 법원이 증거서류와 증거물을 검사에게 반환하지 아니하고 보관하고 있더라도 그 이전에 이미 적법하게 제기된 공소제기의 절차가 위법하지 않다."
VOID = "폐지된 형벌에 관한 법령이 당초부터 위헌·무효인 경우 그 법령을 적용하여 공소가 제기된 피고사건에 대하여 법원은 무죄의 판결을 해야 한다."
TRANSFER = "재판 가운데 추징에 관한 부분만을 불복 대상으로 삼아 상소가 제기된 경우 그 상소의 효력은 그 부분과 불가분의 관계에 있는 본안에 관한 판단 부분에까지 미쳐 그 전부가 상소심에 이심된다."
INDUCE = "수사기관과 직접적인 관련이 없는 甲이 乙의 범의를 유발하여 범행하게 하고 그 정보를 제공하자 수사기관이 이를 근거로 乙을 체포한 경우에는 위법한 수사에 해당한다."


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    assert len(run.ARMS) == len(set(run.ARMS)) == 24
    out = tmp_path / "split468"
    out.mkdir()
    run.persist(out / "lock468", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


def index():
    return fixture(extra={"cpa.324.0": NOTICE, "cpa.342.2": REACH + "."}).idx


def test_boundary_collision():
    scope = inspect(CUSTODY)
    assert not scope.stop and "word_boundary" in scope.cues
    assert read(CUSTODY).effects[0].value == "preserved"
    assert (
        read(CUSTODY.replace("위법하지 않다", "위법하다")).effects[0].value == "invalid"
    )
    assert inspect(CUSTODY.replace("법원이", "법원이 한정하여")).stop == "restriction"
    assert not read(CUSTODY.replace("적법하게", "위법하게"))
    assert not read(CUSTODY.replace("검사에게", "피고인에게"))


@pytest.mark.parametrize(
    "prefix",
    [
        "원칙적으로 ",
        "단, ",
        "다만, ",
        "예외적으로 ",
        "이 사건 ",
        "항상 ",
        "“",
        "제외하고 ",
        "제1조 ",
    ],
)
def test_no_lost_qualifiers(prefix):
    assert not read(prefix + CUSTODY)
    assert not read(prefix + VOID)
    assert not read(prefix + SHORT)


def test_labels_are_local():
    assert inspect("「형사소송법」에 따라 A지방법원이").laws == ("형사소송법",)
    assert inspect("「형사소송법」제7조").stop
    assert inspect("「형사소송법").stop
    assert inspect("피고인(추정)").stop
    assert not inspect("피고인이 범행현장부재(alibi)를 주장").stop
    assert inspect("피고인이 현장(alibi)를 주장").stop
    assert read(INDUCE).effects[0].basis == ("甲", "乙")
    for t in (
        INDUCE.replace("乙을", "甲을"),
        INDUCE.replace("甲", "乙"),
        INDUCE.replace("없는", "있는"),
    ):
        assert not read(t)


def test_two_bound_notice_objects():
    idx = index()
    q = Query(SHORT, DAY)
    state, f, rows, p = Reader(idx, True).evaluate(q)
    assert state == "proved" and p["truth"] and len(p["derivation"]["trace"]) == 2
    assert len(set(x.action for x in f.effects)) == 2
    validate(q, p)
    c = dict(proofs=[p], stop="proved", state="TRUE", review=False)
    assert sum(gaps.signed_leaves(q, f, c).values()) == 2
    with pytest.raises(ValueError):
        gaps.signed_leaves(q, f, dict(c, state="FALSE"))
    with pytest.raises(ValueError):
        prove(idx, q, f, rows[:1])
    with pytest.raises(ValueError):
        prove(idx, q, f, rows[::-1])
    with pytest.raises(ValueError):
        Reader(idx).evaluate(replace(q, day=THEN))
    for field in ("topic", "context", "goal", "hold"):
        assert Reader(idx).evaluate(replace(q, **{field: "별건"}))[0] == "scope"


@pytest.mark.parametrize(
    "before,after",
    [
        ("형을", "유죄판결을"),
        ("재판장", "검사"),
        ("피고인", "피의자"),
        ("고지", "통지"),
        ("상소기간", "공판기일"),
        ("뿐만 아니라", "또는"),
        ("상소기간", "상소할 법원"),
    ],
)
def test_shared_scope(before, after):
    assert not Reader(index()).evaluate(Query(SHORT.replace(before, after), DAY))[-1]


def test_no_short_circuit(monkeypatch):
    from law_rag.reasoning import split468_index as impl

    calls = []

    def lookup(idx, kind, x, scoped):
        calls.append(x.subject)
        return (
            ("bound", True, (), ())
            if x.subject == "항소"
            else ("impact_unresolved", None, ())
        ), {}

    monkeypatch.setattr(impl, "lookup", lookup)
    r = Reader(index())
    for link, op in [("또는", "or"), ("및", "and")]:
        state, f, _, p = r.evaluate(Query(PUBLIC.replace("또는", link), DAY))
        assert state == "partial" and f.operator == op and not p
    assert calls == ["항소", "상고"] * 2


def test_operator_has_effect_after_both_are_known(monkeypatch):
    from law_rag.reasoning import split468_index as impl

    def lookup(idx, kind, x, scoped):
        unit = dict(id="cpa.342.2", day=DAY, hash=digest(x.subject))
        return ("bound", x.subject == "항소", (unit,), ("fixture",)), {}

    monkeypatch.setattr(impl, "lookup", lookup)
    for link, answer in [("또는", True), ("및", False)]:
        q = Query(PUBLIC.replace("또는", link), DAY)
        p = Reader(index()).evaluate(q)[-1]
        assert p["truth"] is answer and len(p["derivation"]["trace"]) == 2


def test_statute_only_does_not_prove_transfer():
    reader = Reader(index(), True)
    assert reader.evaluate(Query(REACH, DAY))[-1]["truth"]
    assert not reader.evaluate(Query(REACH.replace("미친다", "미치지 않는다"), DAY))[
        -1
    ]["truth"]
    state, f, rows, p = reader.evaluate(Query(TRANSFER, DAY))
    assert not p and state == "partial" and [row[1] for row in rows] == [True, None]
    assert not read(TRANSFER.replace("불가분의", "별개의"))
    assert not read(TRANSFER.replace("불가분의 관계에 있는", ""))
    assert not read(TRANSFER.replace("추징", "벌금"))


def test_disposition_requires_original_invalidity():
    assert read(VOID).effects[0].value == "무죄"
    assert read(VOID.replace("무죄", "면소")).effects[0].value == "면소"
    for s in (
        VOID.replace("당초부터", "사후에"),
        VOID.replace("위헌·무효", "폐지"),
        VOID.replace("폐지된", "유효한"),
    ):
        assert not read(s)


def test_prior_audit_links():
    with pytest.raises(ValueError, match="different original"):
        gaps.analyze([], {}, {"prior": "changed"}, {})
    with pytest.raises(ValueError, match="different prior"):
        gaps.analyze([], {"prior": "changed"}, {"prior": digest({})}, {})


def test_pinned_reason_verification_and_hold(monkeypatch):
    from law_rag.reasoning.gap390_retrieve import Hit

    doc = case(
        "처분의 근거를 확인하였다",
        issue="무효인 경우의 처리",
        articles="형사소송법 제364조",
    )
    idx = fixture(doc).idx
    spec = (doc["ref"], 0, digest(doc), (1,), ("근거를확인", "처분의"), "무죄")
    monkeypatch.setitem(sources.REVIEW, "void_from_start", spec)
    # The disposition also requires an express conclusion in the summary.
    h = Hit("p0", "issue", 0, digest(doc["issue"]), 1, False)
    x = read(VOID).effects[0]
    assert sources.check(idx, h, x) == sources.BLOCK
    doc["summary"] = "제325조에 따라 무죄를 선고하여야 한다"
    monkeypatch.setitem(
        sources.REVIEW, "void_from_start", (*spec[:2], digest(doc), *spec[3:])
    )
    method, sign, refs = sources.check(idx, h, x)
    assert sign and method == "void_from_start"
    foot = refs[0]["reasons"][0]
    assert digest(doc["body"][slice(*foot["span"])]) == foot["hash"]
    assert sources.check(idx, h, replace(x, value="면소"))[1] is False
    with pytest.raises(ValueError):
        sources.check(idx, replace(h, stamp="changed"), x)
    idx.book.tl.held.add(doc["ref"])
    assert sources.check(idx, h, x)[0] == "review"
    idx.book.tl.held.clear()
    doc["body"] += " 다만, 예외가 있다."
    assert sources.check(idx, h, x) == sources.BLOCK


def test_public_grounds_partial():
    text = (
        "다음 사유가 있을 경우에는 원심판결에 대한 항소이유로 할 수 있다. "
        + " ".join(f"{i}. 삭제" for i in range(1, 9))
        + " 9. 공판의 공개에 관한 규정에 위반한 때"
    )
    idx = fixture(extra={"cpa.361-5.0": text}).idx
    row = idx.laws["cpa"][0].rows["361-5.0"]
    row["items"] = True
    reader = Reader(idx, True)
    state, f, rows, p = reader.evaluate(Query(PUBLIC, DAY))
    assert state == "partial" and not p and [r[1] for r in rows] == [True, None]
    assert reader.evaluate(Query(PUBLIC.replace(" 또는 상고이유", ""), DAY))[-1][
        "truth"
    ]
    row["caution"] = True
    assert not reader.evaluate(Query(PUBLIC.replace(" 또는 상고이유", ""), DAY))[-1]


def test_question_distances_compare_same_claims():
    old = [
        dict(group=0, claim="a", pending=True),
        dict(group=0, claim="b", pending=True),
        dict(group=1, claim="c", pending=False),
    ]
    new = [dict(old[0], pending=False), *old[1:]]
    assert gaps.transitions(old, new, 2) == {"2->1": 1, "0->0": 1}
    with pytest.raises(ValueError):
        gaps.transitions(old, new[::-1], 2)
    with pytest.raises(ValueError):
        gaps.transitions(old, new, 3)
