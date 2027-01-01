from dataclasses import replace
from types import SimpleNamespace as NS
import pytest

from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.compound_sources import Book
from law_rag.reasoning.gap390_retrieve import Sections
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.clause420_split import split, surface
from law_rag.reasoning.clause420_scope import analyze, features
from law_rag.reasoning.clause420_guard import read, compare
from law_rag.reasoning.clause420_appeal import read as appeal, DEFINITION
from law_rag.reasoning.clause420_index import Reader, prove, probes, digest
from tools import run_clause420 as run, score_clause420 as grade

DAY = "2020-06-01"
THEN = "2011-04-01"
A = "피고인이 신청한 경우에는 검사는 피고인에게 통지서를 송달하여야 한다"
B = "피고인이 신청한 경우에는 법원은 기록을 열람할 수 있다"
BOTH = A.replace("하여야 한다", "하여야 하고, ") + B.split("경우에는 ")[1]
S = "형법 제37조 전단의 경합범에 대하여 항소심이 일부 유죄, 일부 무죄의 판결을 하고 그 판결에 대하여 검사와 피고인 모두 상고하였으나 무죄 부분에 대한 검사의 상고만 이유 있는 경우, 대법원은 무죄 부분만 파기하면 된다"
TITLE = "형법 제37조 전단의 경합범에 대하여 일부 유죄, 일부 무죄를 선고한 항소심 판결에 대하여 쌍방이 상고를 제기하였으나 무죄 부분에 대한 검사의 상고만 이유 있는 경우, 그 파기 범위(=유·무죄 부분 전부)"
RULE = "수개의 범죄사실에 대하여 항소심이 일부는 유죄, 일부는 무죄의 판결을 하고 그 판결에 대하여 피고인 및 검사 쌍방이 상고를 제기하였으나, 유죄 부분에 대한 피고인의 상고는 이유 없고 무죄 부분에 대한 검사의 상고만 이유 있는 경우, 항소심이 유죄로 인정한 죄와 무죄로 인정한 죄가 형법 제37조 전단의 경합범 관계에 있다면 항소심판결의 유죄 부분도 무죄 부분과 함께 파기되어야 한다"


def case(note=RULE, issue=TITLE):
    return dict(
        ref="2011도123",
        kind="판결",
        refs="",
        day=THEN,
        articles="[1] 형법 제37조, 형사소송법 제383조, 제391조",
        summary="[1] " + note,
        issue="[1] " + issue,
        body="【이 유】\n" + note + ".",
    )


def fixture(*laws, docs=()):
    rows = {
        f"{i}.1": dict(text=t)
        for i, t in enumerate(("서류의 제출기간을 정한다.", *laws), 2)
    }
    rows.update({k: dict(text="관련 조항이다.") for k in ("383.0", "391.0")})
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
    idx.laws["criminal"] = [
        Edition(
            "criminal",
            THEN,
            "type",
            {"37.0": dict(text=DEFINITION + " 또는 다른 경우")},
        )
    ]
    idx.sections = Sections(idx)
    return Reader(idx)


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    out = tmp_path / "clause420"
    out.mkdir()
    run.persist(out / "lock420", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


@pytest.mark.parametrize(
    "s",
    [
        A,
        BOTH,
        S,
        "피고인이 말한 ‘필요한 경우’와 (어려운 때에) 관련된 경우에도 법원은 거부할 수 있다.",
    ],
)
def test_boundaries(s):
    parts = split(s)
    assert len(parts) >= 2
    assert "".join(c.body + c.marker for c in parts) == surface(s)
    assert all(surface(s)[c.start : c.end] == c.body + c.marker for c in parts)
    assert parts[-1].relation == "result"


@pytest.mark.parametrize(
    "s",
    [
        "“항상 필요한 경우”이다",
        "‘신청한 때에는’이라고 한다",
        "(필요한 경우) 신청한다",
        "기록을 제출하면 된다",
    ],
)
def test_no_external_guard(s):
    assert features(analyze(s)) == ("no_outer_condition",)


@pytest.mark.parametrize("x", ["(", "’", "「", "[", "『"])
def test_bad_groups(x):
    assert not analyze(x + A)
    assert not read(x + A)


def test_distinct_actors_and_negative():
    parts = analyze(
        "검사가 신청하지 않은 경우 피고인이 동의한 때에는 법원은 즉시 검사의 기록을 반환하여야 한다"
    )
    assert [p.actors for p in parts] == [("검사",), ("피고인",), ("법원",)]
    assert parts[0].negative and not parts[-1].negative
    assert parts[-1].timing and not parts[0].timing
    assert "nested" in features(parts)
    assert analyze(A)[1].recipients == ("피고인",)
    assert analyze(S)[1].actors == ("검사", "피고인")


def test_polarity_and_voice():
    r = fixture(A)
    q = Query(
        "피고인이 신청한 경우, 통지서는 검사에 의하여 피고인에게 송달되어야 한다", DAY
    )
    p = r.evaluate(q)[-1]
    assert p and p["truth"]
    validate(q, p)
    assert (
        r.evaluate(Query(A.replace("하여야 한다", "할 의무가 없다"), DAY))[-1]["truth"]
        is False
    )


@pytest.mark.parametrize(
    "s",
    [
        A.replace("경우에는", "경우에만"),
        A.replace("경우에는", "경우에도"),
        A.replace("신청한", "신청하지 않은"),
        A.replace("피고인에게", "검사에게"),
        A.replace("피고인이", "변호인이"),
        A.replace("하여야 한다", "할 수 있다"),
        A.replace("경우에는", "경우에는 즉시"),
        "다만, " + A,
        "오직 " + A,
        A + " 다만, 예외가 있다.",
        A.replace("신청한 경우에는", "신청한 후"),
    ],
)
def test_changed_scope(s):
    assert not fixture(A).evaluate(Query(s, DAY))[-1]


def test_ordered_guards():
    s = "검사가 동의한 경우에 " + A
    t = "피고인이 신청한 경우에 검사가 동의한 경우에는 검사는 피고인에게 통지서를 송달하여야 한다"
    assert compare(read(s).effects[0], read(t).effects[0]) == ("guard", None)
    assert not fixture(s).evaluate(Query(A, DAY))[-1]


def test_conjoined_requires_two_sources():
    q = Query(BOTH, DAY)
    state, f, rows, p = fixture(A).evaluate(q)
    assert state == "partial" and not p
    with pytest.raises(ValueError):
        prove(q, f, rows)
    state, f, rows, p = fixture(A, B).evaluate(q)
    assert p and p["truth"] and len(p["derivation"]["trace"]) == 2
    assert len(p["ids"]) == 2
    validate(q, p)
    with pytest.raises(ValueError):
        prove(q, f, rows[:1])


def test_conflicting_statutes():
    r = fixture(A, A.replace("하여야 한다", "할 의무가 없다"))
    assert r.evaluate(Query(A, DAY))[0] == "conflict"


def test_scoped_rule_both_portions():
    q = Query(S, DAY)
    r = fixture(docs=[case()])
    assert not r.evaluate(q)[-1]
    r = Reader(r.index, True)
    state, f, rows, p = r.evaluate(q)
    assert state == "proved" and [x[1] for x in rows] == [False, True]
    assert p["truth"] is False and len(p["derivation"]["trace"]) == 2
    validate(q, p)
    yes = S.replace(
        "무죄 부분만 파기하면 된다", "무죄 부분도 유죄 부분과 함께 파기하여야 한다"
    )
    assert r.evaluate(Query(yes, DAY))[-1]["truth"]


@pytest.mark.parametrize(
    "a,b",
    [
        ("전단", "후단"),
        ("검사와 피고인 모두", "검사만"),
        ("항소심이", "제1심이"),
        ("검사의 상고만", "피고인의 상고만"),
        ("무죄 부분만", "무죄 부분"),
        ("이유 있는", "이유 없는"),
        ("대법원은", "고등법원은"),
    ],
)
def test_no_other_participants_or_posture(a, b):
    assert not appeal(S.replace(a, b))


@pytest.mark.parametrize(
    "field,a,b",
    [
        ("issue", "전부", "일부"),
        ("summary", "제37조", "제38조"),
        ("body", "쌍방", "일방"),
        ("articles", "391", "392"),
    ],
)
def test_crosscheck(field, a, b):
    d = case()
    d[field] = d[field].replace(a, b)
    r = Reader(fixture(docs=[d]).index, True)
    assert not r.evaluate(Query(S, DAY))[-1]


def test_probe():
    r = fixture(A, B)
    r.index.clauses = r
    assert probes(r.index)["counts"] == dict(confirmed=2, only=2, even=2)


def test_linked_failure_attribution():
    from tools.gaps_clause420 import bottleneck

    for s, reason in [
        (A, "parsed"),
        ("“검사가 신청한 경우”는 인용이다", "no_outer_condition"),
        (
            "검사가 신청하였으나 피고인이 취소한 경우 법원은 거절할 수 있다",
            "linked_before_guard",
        ),
        ("검사가 신청한 경우 법원은 이를 처리한다", "untyped_result"),
    ]:
        assert bottleneck(s, analyze(s)) == reason


def test_crosscheck_unchanged_generic_principle():
    d = case(A, "신청 시 송달 의무")
    r = fixture(docs=[d])
    q = Query(A, DAY)
    assert r.evaluate(q)[-1]["truth"]
    d["body"] = d["body"].replace("검사는", "법원은")
    assert not r.evaluate(q)[-1]


def test_date_and_article_change():
    d = case()
    r = Reader(fixture(docs=[d]).index, True)
    q = Query(S, DAY)
    with pytest.raises(ValueError):
        r.evaluate(replace(q, day=THEN))
    r.index.laws["criminal"].append(
        Edition("criminal", DAY, "new", {"37.0": dict(text="다른 정의")})
    )
    assert not r.evaluate(q)[-1]


@pytest.mark.parametrize("key", ["context", "hold", "topic", "goal"])
def test_preserve_review(key):
    assert (
        fixture(A).evaluate(replace(Query(A, DAY), **{key: "다른 사건"}))[0] == "scope"
    )


def test_scope_manifest_and_pending_counts(monkeypatch):
    from tools import gaps_clause420 as g
    from dataclasses import asdict

    rows = ["fixture"]
    q = Query(
        "피고인 甲이 「법률」 제3조에 따라 신청한 경우, 법원은 통지를 하여야 한다", DAY
    )
    monkeypatch.setattr(g, "projection_groups", lambda *args: [(None, [("q", "a", q)])])
    parts = analyze(q.text)
    c = dict(claim="a", query=q.key, state="UNDECIDED")
    item = dict(
        claim="a",
        pending=True,
        target=True,
        group=0,
        baseline="unsupported",
        focus=True,
        state="unsupported",
        markers=["condition"],
        features=features(parts),
        reading=None,
        partition=digest([asdict(x) for x in parts]),
    )
    packet = dict(
        year=2014,
        paper=digest(rows),
        audit=[item],
        records=dict(full=[dict(checks=[c])]),
    )
    result = g.analyze(rows, packet)
    assert result["complex_markers"] == {"participants": 1, "citation": 1}
    assert result["pending_focus"] == {"protected_or_complex": 1}
    item["features"] = []
    with pytest.raises(ValueError):
        g.analyze(rows, packet)


def test_changed_trace_is_rejected():
    r = Reader(fixture(docs=[case()]).index, True)
    q = Query(S, DAY)
    p = r.evaluate(q)[-1]
    p["derivation"]["trace"].popitem()
    with pytest.raises(ValueError):
        validate(q, p)


def test_shared_evidence_for_both_portions_is_not_two_votes():
    q = Query(S, DAY)
    r = Reader(fixture(docs=[case()]).index, True)
    p = r.evaluate(q)[-1]
    assert len(p["derivation"]["trace"]) == 2
    assert len(p["ids"]) == len(set(p["ids"])) == 4
