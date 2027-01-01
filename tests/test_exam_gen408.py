from dataclasses import replace
from types import SimpleNamespace as NS
import pytest

from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.compound_sources import Book
from law_rag.reasoning.gap390_retrieve import Sections
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.gen408_audit import record, summarize, digest
from law_rag.reasoning.gen408_degree import pair, agree
from law_rag.reasoning.gen408_index import Reader, Union, combine
from law_rag.reasoning.gen408_sources import read, inspect
from tools import run_gen408 as run, score_gen408 as grade

DAY = "2020-06-01"
THEN = "2011-04-01"
NOTE = "재심절차에 있어 그 신청에 관하여는 신청의 구체적인 경위를 상세하게 기재하여야 할 필요는 없고, 신청의 취지가 확인되었다는 것만 기재하면 된다"
ISSUE = "재심절차에서 신청의 기재 정도"
CLAIM = (
    NOTE.replace("에 있어 그", "의")
    .replace("관하여는", "대해서는")
    .replace("하여야 할", "할")
)
A = "피고인은 해당 신청서의 사본을 열람할 수 없다"
B = "검사는 관련 기록의 보관을 청구할 수 있다"
BOTH = A.replace("수 없다", "수는 없으나, ") + B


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


def test_pair_trace():
    reader = fixture(docs=[case()])
    q = Query(CLAIM, DAY)
    state, f, rows, path = reader.evaluate(q)
    assert state == "proved" and path["truth"] and len(path["derivation"]["trace"]) == 2
    assert set(path["ids"]) == {"p0", "cpa.2.1"}
    validate(q, path)
    with pytest.raises(ValueError):
        combine(q, f, rows[:1])
    with pytest.raises(ValueError):
        combine(replace(q, text=q.text + "예외"), f, rows)
    path["derivation"]["trace"].popitem()
    with pytest.raises(ValueError):
        validate(q, path)


@pytest.mark.parametrize(
    "domain,topic,verb",
    [
        ("신청절차", "신청", "설명"),
        ("심리절차", "의견", "명시"),
        ("항소절차", "주장", "기재"),
    ],
)
def test_other_topics(domain, topic, verb):
    def adapt(s):
        return (
            s.replace("재심절차", "절차명")
            .replace("신청", topic)
            .replace("절차명", domain)
            .replace("기재", verb)
        )

    reader = fixture(docs=[case(adapt(NOTE), adapt(ISSUE))])
    for need, truth in (("없고", True), ("있고", False)):
        p = reader.evaluate(Query(adapt(CLAIM).replace("없고", need), DAY))[-1]
        assert p and p["truth"] is truth


@pytest.mark.parametrize("change", ["위임", "취지", "경위", "단서", "절차", "연결"])
def test_no_partial_or_scope_change(change):
    s = {
        "위임": CLAIM.replace("기재", "설명"),
        "취지": CLAIM.replace("취지", "범위"),
        "경위": CLAIM.replace("경위", "내용"),
        "단서": CLAIM + ". 다만, 예외가 있다.",
        "절차": CLAIM.replace("재심", "상고"),
        "연결": CLAIM.replace("없고", "없거나"),
    }[change]
    assert not fixture(docs=[case()]).evaluate(Query(s, DAY))[-1]


@pytest.mark.parametrize("key", ["hold", "topic", "context", "goal"])
def test_scope(key):
    assert fixture(A).evaluate(replace(Query(A, DAY), **{key: "별건"}))[0] == "scope"


def test_source_must_agree():
    note = pair(NOTE)
    assert not agree(ISSUE, note, pair(NOTE.replace("취지", "장소")))
    for d in (
        case(body=NOTE.replace("경위", "내용")),
        case(issue="별건"),
        dict(case(), articles="[2] 형사소송법 제2조 제1항"),
        dict(case(), articles="[1] 형사소송법 제99조"),
    ):
        assert not fixture(docs=[d]).evaluate(Query(CLAIM, DAY))[-1]


def test_partial_does_not_bind_even_when_first_false():
    q = Query(BOTH.replace("수는 없", "수는 있"), DAY)
    state, _, rows, p = fixture(A).evaluate(q)
    assert state == "partial" and rows[0][1] is False and not p
    p = fixture(A, B).evaluate(q)[-1]
    assert p and not p["truth"]
    assert fixture(A, B).evaluate(Query(BOTH, DAY))[-1]["truth"]
    assert not read("청구한 경우에는 " + BOTH)


def test_conflict():
    q = Query(A, DAY)
    a = fixture(A)
    b = fixture(A.replace("없다", "있다"))
    assert Union(a, b).evaluate(q)[0] == "conflict"
    assert fixture(A, A.replace("없다", "있다")).evaluate(q)[0] == "conflict"


def test_dated_and_bound():
    r = fixture(A)
    with pytest.raises(ValueError):
        r.evaluate(Query(A, THEN))
    hit = r.scan(Query(A, DAY))[0][0]
    with pytest.raises(ValueError):
        inspect(r.index, replace(hit, stamp="wrong"))


def test_unparsed_retrieval_and_audit():
    q = Query(A + "고 단정하기는 어렵다", DAY)
    r = fixture(A)
    hits, states, _ = r.scan(q)
    assert hits and r.evaluate(q)[0] == "unsupported"
    c = dict(claim="a", query=q.key, state="UNDECIDED")
    row = record(q, c, dict(claim="a", checks=[]), c, 1, r.evaluate(q), hits, states, 0)
    out = summarize([row, dict(row, claim="b")])
    assert (
        out["hits"] == 2
        and out["affected"] == {"unsupported": 1}
        and out["remaining"] == {"2": 1}
    )
    with pytest.raises(ValueError):
        summarize([row, row])
    with pytest.raises(ValueError):
        record(
            q,
            c,
            dict(claim="a", checks=[]),
            dict(c, claim="b"),
            1,
            r.evaluate(q),
            hits,
            states,
            0,
        )


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    out = tmp_path / "gen408"
    out.mkdir()
    run.persist(out / "lock408", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


def test_joint_counts_are_per_question(monkeypatch):
    from tools import gaps_gen408 as gap

    qs = [Query(A, DAY), Query(B, DAY)]
    rows = ["test"]
    monkeypatch.setattr(
        gap,
        "projection_groups",
        lambda *args: [(None, [(str(n), str(n), q) for n, q in enumerate(qs)])],
    )
    audit = [
        dict(group=0, claim=str(n), pending=True, state="unsupported") for n in range(2)
    ]
    checks = [
        dict(claim=str(n), query=q.key, state="UNDECIDED") for n, q in enumerate(qs)
    ]
    run = dict(
        paper=digest(rows),
        year=2014,
        records=dict(full=[dict(checks=checks)]),
        audit=audit,
    )
    assert gap.analyze(rows, run)["joint"] == {"unsupported": 1}
    audit[0]["group"] = 1
    with pytest.raises(ValueError):
        gap.analyze(rows, run)


def test_guard_and_effect_are_separate():
    s = "기록이 공개된 경우에는 " + A
    reader = fixture(s)
    assert reader.evaluate(Query(s, DAY))[-1]["truth"]
    assert reader.evaluate(Query(s.replace("공개된", "이관된"), DAY))[0] == "condition"
    assert reader.evaluate(Query(s.replace("열람", "제출"), DAY))[0] == "effect"
    assert not reader.evaluate(Query(A, DAY))[-1]


def test_no_projection_from_proviso():
    assert not fixture(
        A + ". 다만, 사전에 허가를 받은 때에는 그러하지 아니하다."
    ).evaluate(Query(A, DAY))[-1]


def test_inconsistent_or_unavailable_opinion():
    q = Query(CLAIM, DAY)
    r = fixture(docs=[case()])
    r.index.supplement.held.add("2011도123")
    assert r.evaluate(q)[-1] is None
    r = fixture(docs=[case()])
    r.index.book.tl.docs["p0"]["body"] = (
        "【이 유】\n" + NOTE.replace("없고", "있고") + "."
    )
    assert not r.evaluate(q)[-1]


def test_freeze_rejects_same_file(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "DAYS", {2014: DAY})
    directory = tmp_path / "gen408"
    for mode in ("normal", "reverse"):
        (directory / mode).mkdir(parents=True)
    a, b = [directory / mode / "gen2014" for mode in ("normal", "reverse")]
    run.persist(a, {"year": 2014})
    b.hardlink_to(a)
    with pytest.raises(ValueError, match="invalid replay"):
        run.freeze(tmp_path)
