from dataclasses import replace
from types import SimpleNamespace as NS
import pytest

from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.compound_sources import Book
from law_rag.reasoning.gap390_retrieve import Sections
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.gen408_index import Union
from law_rag.reasoning.track432_index import Reader, prove, read, digest, sentence
from law_rag.reasoning.track432_sources import RULES
from tools import run_track432 as run, score_track432 as grade

DAY = "2016-02-02"
THEN = "2011-01-01"
PAIR = "일반형사재판에서는 공판준비절차는 임의적이지만, 국민참여재판에서는 필수적이다."
BURDEN = "통지사실에 관한 입증은 엄격한 증명의 대상이면서도 증명책임이 검사에게 있다."


def fixture(*docs, omit="", flag="", change="", tie=False, future=False):
    cpa = {}
    jury = {}
    for k, raw in RULES.items():
        if k == omit:
            continue
        r = dict(text=raw + "." if k != change else raw.split("다만")[0] + " 변경")
        if k == flag:
            r.update(transition=True)
        family, name = k.split(".", 1)
        (cpa if family == "cpa" else jury)[name] = r
    laws = dict(
        cpa=[Edition("cpa", THEN, "c", cpa)],
        jury=[Edition("jury", "2022-01-01" if future else THEN, "j", jury)],
    )
    if tie:
        laws["jury"].append(Edition("jury", THEN, "j2", {}))
    book = Book(
        NS(
            docs={f"p{i}": d for i, d in enumerate(docs)}, day=DAY, held=set(), edges=[]
        ),
        [dict(day=THEN, id="c", rows={"cpa." + k: v for k, v in cpa.items()})],
    )
    idx = NS(book=book, laws=laws, supplement=NS(held=set(), docs={}))
    idx.sections = Sections(idx)
    return Reader(idx)


def case(leaf, ref="2011도42", issue="통지사실에 관한 입증의 기준"):
    s = sentence(leaf)
    return dict(
        ref=ref,
        kind="판결",
        refs="",
        day=THEN,
        articles="형사소송법 제266조의5 제1항",
        issue=issue,
        summary=s,
        body="【이 유】\n" + s + ".",
    )


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    assert len(run.ARMS) == len(set(run.ARMS)) == 12
    out = tmp_path / "track432"
    out.mkdir()
    run.persist(out / "lock432", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


@pytest.mark.parametrize("join", ["이지만", "이나", "이며", "이고", "이면서도"])
@pytest.mark.parametrize("event", ["공판준비절차", "공판준비기일"])
def test_local_proofs(join, event):
    q = Query(PAIR.replace("이지만", join).replace("공판준비절차", event), DAY)
    r = fixture()
    result, audit = r.scan(q)
    state, f, rows, p = result
    assert state == "proved" and p["truth"] and len(p["derivation"]["trace"]) == 2
    assert audit[0]["leaf"] != audit[1]["leaf"]
    assert r.controls(q, result) == 11
    validate(q, p)
    assert all(
        u["id"].startswith("cpa.") and isinstance(u["scope"], str) for u in rows[0][2]
    )
    assert all(u["id"].startswith("jury.") for u in rows[1][2])
    with pytest.raises(ValueError):
        prove(r.idx, q, f, rows[::-1])
    with pytest.raises(ValueError):
        prove(r.idx, q, f, rows[:1])
    with pytest.raises(ValueError):
        prove(r.idx, q, f, [rows[0], ("bound", True, rows[1][2][:1], rows[1][3])])
    with pytest.raises(ValueError):
        validate(q, dict(p, trace=p["trace"][1:]))


@pytest.mark.parametrize(
    "text,expected",
    [
        (
            "공판준비기일은 국민참여재판에서는 필수적 절차이고 통상재판에서는 재량적이다",
            True,
        ),
        ("국민참여재판에서 공판준비절차는 필수적인 절차가 아니다", False),
        ("통상형사재판에서 공판준비기일의 지정은 임의적이다", True),
        (
            "공판준비절차는 통상재판에서는 필수적이 아니지만 국민참여재판에서는 의무적이다",
            True,
        ),
        (PAIR.replace("임의적", "필수적"), False),
        (PAIR.replace("필수적", "임의적"), False),
    ],
)
def test_modality(text, expected):
    p = fixture().evaluate(Query(text, DAY))[-1]
    assert p and p["truth"] is expected


@pytest.mark.parametrize(
    "s",
    [
        "다만, " + PAIR,
        "‘" + PAIR + "’",
        PAIR.replace("이지만", "이더라도"),
        PAIR.replace("이지만", "이라면"),
        PAIR.replace("이지만", "이거나"),
        PAIR.replace("이지만", "이라는 주장도 있으나"),
        PAIR.replace("국민참여재판", "국민참여재판대상사건"),
        PAIR.replace("국민참여재판", "통상재판"),
        PAIR.replace("임의적", "금지된 절차"),
        PAIR.replace("필수적", "항상 필수적"),
        PAIR.replace("필수적", "배제결정 후에도 필수적"),
        PAIR.replace("필수적", "공판준비기일은 필수적"),
        PAIR + " 단, 이송된 경우는 제외한다.",
        PAIR.replace("국민참여재판에서는", ""),
        "피고인이 신청하면 " + PAIR,
        "「법률」의 규정과 관련하여 " + BURDEN,
        BURDEN.replace("이면서도", "이라도"),
    ],
)
def test_do_not_drop_conditions(s):
    assert not read(s)


@pytest.mark.parametrize("key", list(RULES))
def test_statutory_dependencies(key):
    for how in ("omit", "flag", "change"):
        q = Query(
            PAIR.replace("공판준비절차", "공판준비기일").replace("임의적", "필수적"),
            DAY,
        )
        state, _, rows, p = fixture(**{how: key}).evaluate(q)
        assert not p and state in ("partial", "restriction")
        assert sum(x[0] == "bound" for x in rows) == 1
        if key.startswith("jury."):
            assert rows[0][1] is False


def test_dates_and_confidential_context():
    q = Query(PAIR, DAY)
    for r in (fixture(tie=True), fixture(future=True)):
        assert r.evaluate(q)[0] == "partial"
    r = fixture()
    with pytest.raises(ValueError):
        r.evaluate(replace(q, day=THEN))
    for k in ("hold", "goal", "topic", "context"):
        assert r.evaluate(replace(q, **{k: "별건"}))[0] == "scope"


def test_burden_requires_two_independent_authorities():
    q = Query(BURDEN, DAY)
    a, b = read(q.text).effects
    assert a.subject == b.subject and a.role != b.role
    d1 = case(a)
    d2 = case(b, "2011도43")
    assert fixture(d1).evaluate(q)[0] == "partial"
    r = fixture(d1, d2)
    state, _, rows, p = r.evaluate(q)
    assert state == "proved" and p["truth"] and len(rows) == 2
    assert all(
        any(u["id"] == "p" + str(i) for u in row[2]) for i, row in enumerate(rows)
    )
    r.idx.supplement.held.add(d1["ref"])
    assert not r.evaluate(q)[-1]
    assert not fixture(d1, dict(d2, body="【이 유】\n다른 사안이다.")).evaluate(q)[-1]
    assert not fixture(d1, case(replace(b, value="피고인"), "2011도44")).evaluate(q)[-1]
    opposite = case(replace(a, value="자유로운"), "2011도45")
    assert fixture(d1, d2, opposite).evaluate(q)[0] == "conflict"


def test_conflicting_principle_and_route():
    q = Query(PAIR, DAY)
    x = read(q.text).effects[0]
    d = case(replace(x, mode="required"), issue="통상재판에서 공판준비절차의 성격")
    assert fixture(d).evaluate(q)[0] == "conflict"
    prior = NS(evaluate=lambda q: ("proved", None, [], dict(truth=False)))
    assert Union(prior, fixture()).evaluate(q)[0] == "conflict"


def test_order_and_polarity_matrix():
    """64 synthetic comparisons. Same scopes with either order and polarity."""
    from itertools import product

    reader = fixture()
    count = 0
    for event in ("공판준비절차는", "공판준비기일은"):
        for a, b, c, d in product((False, True), repeat=4):
            left = (
                "통상의 형사재판에서는 "
                + ("필수적" if a else "임의적")
                + (" 절차가 아니다" if b else " 절차이다")
            )
            right = (
                "국민참여재판에서는 "
                + ("필수적" if c else "임의적")
                + (" 절차가 아니다" if d else " 절차이다")
            )
            fingerprints = []
            for first, last in ((left, right), (right, left)):
                link = first.removesuffix("다") + "지만, "
                q = Query(event + link + last, DAY)
                state, f, rows, p = reader.evaluate(q)
                assert state == "proved" and p["truth"] == ((a == b) and (c != d))
                signs = {
                    x.scope.track: row[1]
                    for x, row in zip(f.effects, rows, strict=True)
                }
                assert signs == {"ordinary": a == b, "jury": c != d}
                fingerprints.append(sorted(p["ids"]))
                count += 1
            assert fingerprints[0] == fingerprints[1]
    assert count == 64


def test_audit_detects_mixed_leaf_searches(monkeypatch):
    from tools import gaps_track432 as gaps

    q = Query(PAIR, DAY)
    (_, f, _, _), checks = fixture().scan(q)
    monkeypatch.setattr(
        gaps, "projection_groups", lambda *_: [(None, [(0, "claim", q)])]
    )
    item = dict(
        group=0,
        claim="claim",
        pending=False,
        target=True,
        atoms=2,
        bound=2,
        reading=f.kind,
        leaf_checks=checks,
    )
    c = dict(claim="claim", state="TRUE", query=q.key)
    run_data = dict(
        year=2014, paper=digest([]), audit=[item], records=dict(full=[dict(checks=[c])])
    )
    out = gaps.analyze([], run_data)
    assert out["remaining_in_improved_questions"] == {"0": 1}
    assert out["leaf_outcomes"] == {"ordinary.bound": 1, "jury.bound": 1}
    checks.reverse()
    with pytest.raises(ValueError, match="unbound leaf"):
        gaps.analyze([], run_data)


def test_non_authoritative_side_conditions():
    a, b = read(BURDEN).effects
    q = Query(BURDEN, DAY)
    for issue in ("다른 쟁점", "통지사실에 관한 입증의 예외"):
        r = fixture(case(a, issue=issue), case(b, "2011도43"))
        assert r.evaluate(q)[0] == "restriction"
    r = fixture(case(a), case(b, "2011도43"))
    r.idx.book.tl.docs["p1"]["summary"] = "다른 요지"
    # The retriever may have selected the issue rather than the summary.
    r.idx.book.tl.docs["p1"]["issue"] = "다른 쟁점"
    with pytest.raises(ValueError, match="changed retrieval item"):
        r.evaluate(q)
