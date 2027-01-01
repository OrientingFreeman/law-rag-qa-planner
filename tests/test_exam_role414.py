from dataclasses import replace
from types import SimpleNamespace as NS
import pytest

from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.compound_sources import Book
from law_rag.reasoning.gap390_retrieve import Sections
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.role414_index import Reader, probes, conclude
from law_rag.reasoning.role414_voice import render, modal
from law_rag.reasoning.role414_conditions import read
from law_rag.reasoning.role414_audit import record, summarize
from law_rag.reasoning.match366_frame import digest
from tools import run_role414 as run, score_role414 as grade

DAY = "2020-06-01"
THEN = "2011-04-01"
A = "검사는 피고인에게 신청서를 송달하여야 한다"
B = "법원은 소송기록을 열람할 수 있다"
C = "자료가 제공된 경우에는 검사는 통지서를 제출하여야 한다"
ISSUE = "사건의 신고자인 검사 또는 기록을 열람한 검사가 참여한 조사 절차의 적법 여부"
NOTE = "사건의 신고자인 검사가 그 사건의 조사 절차에 참여하거나, 기록을 열람한 검사가 다시 조사 절차에 참여하였다는 이유만으로 바로 그 조사 절차가 위법하다고 볼 수는 없다"
CLAIM = "사건의 신고자인 검사가 그 사건의 조사 절차에 참여한 경우는 위법한 조사 절차에 해당한다"
NEED = "특수한 신청행위가 오인으로 인하여 행하여진 경우, 그 행위가 무효로 되기 위하여는 오인이 신청인이 책임질 수 없는 사유로 발생하였을 것이 요구된다"
LIST = "특수한 신청행위가 오인으로 인하여 행하여진 경우, 오인에 의한 신청행위가 무효로 되기 위하여서는 첫째 중요한 사정에 오인이 있고, 둘째 오인이 신청인이 책임질 수 없는 사유로 인하여 발생하였으며, 셋째 현저한 영향이 있을 것 등 세 가지 요건을 필요로 한다"


def numbered():
    return dict(
        ref="2011도111",
        day=THEN,
        kind="판결",
        refs="",
        issue="가. 오인으로 인하여 행하여진 특수한 신청행위가 무효로 인정되기 위한 요건 나. 판단 사례",
        summary="가. " + LIST + ". 나. 적용 사례",
        articles="가.나. 형사소송법 제2조 제1항 / 나. 형사소송법 제4조",
        body="【이 유】\n이와 같이 " + LIST + "고 해석된다.",
    )


def case(note=NOTE, issue=ISSUE, body=None):
    return dict(
        ref="2011도123",
        kind="판결",
        refs="",
        day=THEN,
        articles="[1] 형사소송법 제2조 제1항",
        summary="[1] " + note,
        issue="[1] " + issue,
        body="【이 유】\n" + (body or note) + ".",
    )


def fixture(*laws, docs=()):
    rows = {
        f"{i}.1": dict(text=t)
        for i, t in enumerate(("서류의 제출기간을 정한다.", *laws), 2)
    }
    chain = [Edition("cpa", day, "v" + day, rows.copy()) for day in (THEN, DAY)]
    book = Book(
        NS(
            docs={f"p{i}": d for i, d in enumerate(docs)}, day=DAY, held=set(), edges=[]
        ),
        [
            dict(
                id=v.source, day=v.day, rows={"cpa." + k: r for k, r in v.rows.items()}
            )
            for v in chain
        ],
    )
    idx = NS(book=book, laws={"cpa": chain}, supplement=NS(held=set(), docs={}))
    idx.sections = Sections(idx)
    return Reader(idx)


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    out = tmp_path / "role414"
    out.mkdir()
    run.persist(out / "lock414", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


@pytest.mark.parametrize("law", [A, B, C])
@pytest.mark.parametrize("form", ["active", "passive", "nominal"])
def test_modal(law, form):
    r = fixture(law)
    a = modal(law)
    for sign in (True, False):
        s = render(replace(a, sign=sign), form)
        assert modal(s) == replace(a, sign=sign)
        q = Query(s, DAY)
        p = r.evaluate(q)[-1]
        assert p and p["truth"] is sign and p["ids"] == ["cpa.3.1"]
        validate(q, p)


@pytest.mark.parametrize(
    "s",
    [
        "피고인은 검사에게 신청서를 송달하여야 한다",
        "검사는 신청서를 송달하여야 한다",
        "검사는 피고인에게 신청서를 송달할 수 있다",
        "검사는 피고인에게 즉시 신청서를 송달하여야 한다",
        "검사는 피고인에게 신청서만을 송달하여야 한다",
        "검사는 피고인 또는 변호인에게 신청서를 송달하여야 한다",
        "검사는 통지서를 제출하여야 한다",
        "자료가 누락된 경우에는 검사는 통지서를 제출하여야 한다",
        "자료가 제공된 경우에만 검사는 통지서를 제출하여야 한다",
    ],
)
def test_no_role_loss(s):
    assert not fixture(A, C).evaluate(Query(s, DAY))[-1]


def test_limit_not_opposite():
    r = fixture(docs=[case()])
    q = Query(CLAIM, DAY)
    p = r.evaluate(q)[-1]
    assert p and not p["truth"] and p["method"] == "role_sufficient"
    validate(q, p)
    denial = CLAIM.replace(
        "한 경우는 위법한 조사 절차에 해당한다",
        "하였다는 사정만으로 그 조사 절차가 위법하다고 볼 수 없다",
    )
    assert r.evaluate(Query(denial, DAY))[-1]["truth"]
    for other in (
        CLAIM.replace("해당한다", "해당하지 않는다"),
        CLAIM.replace("위법한", "적법한"),
        CLAIM.replace("그 사건의", "다른 사건의"),
        CLAIM.replace("참여", "관여"),
        CLAIM.replace("경우는", "경우에만"),
    ):
        assert not r.evaluate(Query(other, DAY))[-1]


def test_requirements_not_sufficient():
    r = fixture(docs=[numbered()])
    q = Query(NEED, DAY)
    state, f, rows, p = r.evaluate(q)
    assert state == "proved" and p["truth"] and set(p["ids"]) == {"p0", "cpa.2.1"}
    validate(q, p)
    assert not r.evaluate(Query(NEED.replace("요구된다", "요구되지 않는다"), DAY))[-1][
        "truth"
    ]
    for s in (
        NEED.replace("요구된다", "충분하다"),
        NEED.replace("신청인이", "검사가"),
        NEED.replace("무효", "유효"),
        NEED.replace("오인이", "착오가"),
    ):
        assert not r.evaluate(Query(s, DAY))[-1]
    with pytest.raises(ValueError):
        conclude(replace(q, text=NEED.replace("무효", "유효")), f, rows[0])


@pytest.mark.parametrize(
    "field,a,b",
    [
        ("issue", "무효", "유효"),
        ("body", "셋째", "넷째"),
        ("body", "책임질 수 없는", "책임질 수 있는"),
        ("summary", "둘째", "첫째"),
        ("articles", "가.나.", "나.가."),
        ("articles", "가.나.", "가.다."),
        ("articles", "제2조", "제5조"),
    ],
)
def test_no_broken_list(field, a, b):
    d = numbered()
    d[field] = d[field].replace(a, b)
    assert not fixture(docs=[d]).evaluate(Query(NEED, DAY))[-1]


@pytest.mark.parametrize(
    "field,a,b",
    [
        ("issue", "참여", "개입"),
        ("body", "위법", "적법"),
        ("summary", "사건의", "별건의"),
        ("articles", "제2조", "제5조"),
    ],
)
def test_authorities_must_agree(field, a, b):
    d = case()
    d[field] = d[field].replace(a, b)
    assert not fixture(docs=[d]).evaluate(Query(CLAIM, DAY))[-1]


def test_scope_dates_conflict_and_changes():
    q = Query(B, DAY)
    r = fixture(B, B.replace("있다", "없다"))
    assert r.evaluate(q)[0] == "conflict"
    with pytest.raises(ValueError):
        r.evaluate(replace(q, day=THEN))
    r = fixture(B)
    for k in ("topic", "goal", "hold", "context"):
        assert r.evaluate(replace(q, **{k: "사안"}))[0] == "scope"
    r.index.book.current["rows"]["cpa.3.1"]["text"] = A
    with pytest.raises(ValueError):
        r.evaluate(q)


def test_probes():
    r = fixture(A, B, C)
    r.index.roles = r
    out = probes(r.index)
    assert out["counts"] == dict(bindings=3, active=6, passive=6, nominal=6)


def test_audit_manifest_and_groups():
    r = fixture(A)
    q = Query(A, DAY)
    result, hits, checks = r.analyze(q)
    manifest = digest([(h.key, h.lane, h.number, h.stamp, h.score) for h in hits])
    old = dict(
        group=2,
        pending=True,
        claim="x",
        screens=[],
        manifest=manifest,
        state="unsupported",
    )
    c = dict(claim="x", query=q.key, state="UNDECIDED")
    row = record(q, c, old, dict(c, state="TRUE"), 2, result, hits, checks, 0)
    out = summarize([row])
    assert out["recovered"] == {"modal": 1} and out["newly_confirmed"] == 1
    for change in (dict(manifest="altered"), dict(group=1), dict(pending=False)):
        with pytest.raises(ValueError):
            record(q, c, dict(old, **change), c, 2, result, hits, checks, 0)


def test_new_reader_keeps_necessary_and_sufficient_separate():
    assert read(CLAIM).kind == "sufficient"
    assert read(NEED).kind == "necessary"
    assert read(NEED.replace("요구된다", "충분하다")) is None
    assert read(CLAIM.replace("위법한", "적법한")) is None


def test_post_inference_group_and_pending_status(monkeypatch):
    from tools import gaps_role414 as gap

    q = Query(B, DAY)
    rows = ["fixture"]
    monkeypatch.setattr(
        gap, "projection_groups", lambda *args: [(None, [("b", "k", q)])]
    )
    c = dict(claim="k", query=q.key, state="UNDECIDED")
    a = dict(
        claim="k",
        pending=True,
        prior="missing",
        state="unsupported",
        reading=None,
        group=0,
    )
    data = dict(
        year=2014, paper=digest(rows), audit=[a], records=dict(full=[dict(checks=[c])])
    )
    report = gap.analyze(rows, data)
    assert report["joint"] == {"missing": 1} and report["role_states"] == {
        "unsupported": 1
    }
    c["state"] = "TRUE"
    with pytest.raises(ValueError):
        gap.analyze(rows, data)


def test_unresolved_distance_uses_questions_not_number_of_proofs(monkeypatch):
    from tools import gaps_role414 as gap

    rows = ["synthetic"]
    qs = [Query(s, DAY) for s in (A, B, C)]
    monkeypatch.setattr(
        gap,
        "projection_groups",
        lambda *args: [(None, [("q", str(i), q) for i, q in enumerate(qs)])],
    )
    checks = [
        dict(claim=str(i), query=q.key, state="TRUE" if i < 2 else "UNDECIDED")
        for i, q in enumerate(qs)
    ]
    audit = [
        dict(
            claim=str(i),
            target=True,
            pending=i == 2,
            group=0,
            prior="unsupported",
            state="unsupported" if i == 2 else "proved",
            markers=["condition", "passive"],
            reading=None,
        )
        for i in range(3)
    ]
    data = dict(
        year=2014,
        paper=digest(rows),
        records=dict(full=[dict(checks=checks)]),
        audit=audit,
    )
    report = gap.analyze(rows, data)
    assert report["remaining_in_improved_questions"] == {"1": 1}
    assert report["unparsed_condition_questions"] == 1
    assert report["unparsed_combinations"] == {"condition+passive": 1}


def test_short_role_recall_and_no_unguarded_inheritance():
    r = fixture(C)
    r.index.sections = NS(rank=lambda *a: ())
    q = Query(render(modal(C), "passive"), DAY)
    assert r.evaluate(q)[-1]["truth"]
    assert r.evaluate(Query("검사는 통지서를 제출하여야 한다", DAY))[-1] is None
