"""335–338. Synthetic controls; no corpus, exam keys, or model."""

from dataclasses import replace
import pytest
from tools import run_scope338 as run, score_scope338 as score
from law_rag.reasoning.link334_index import Query, validate, digest
from law_rag.reasoning.link334_search import Search
from law_rag.reasoning.scope338_audit import profile, review, summary
from law_rag.reasoning.scope338_links import Citations
from law_rag.reasoning.scope338_logic import conjunction, statutory
from law_rag.reasoning.scope338_rank import Ranking, scores, top
from law_rag.reasoning.integrated274_routes import plan
from law_rag.reasoning.meaning_norm import proof

DAY = "2020-08-01"
FIRST = "기간의 계산에 관하여는 일로 계산하는 것은 초일을 산입하지 아니한다. 단, 시효와 구속기간의 초일은 시간을 계산함이 없이 1일로 산정한다."
LAST = "기간의 말일이 휴일 또는 토요일에 해당하는 날은 기간에 산입하지 아니한다. 단, 시효와 구속의 기간에 관하여서는 예외로 한다."
PERIOD = "구속기간을 계산할 때에는 초일은 시간을 계산함이 없이 1일로 산정하며, 구속기간의 말일이 휴일 또는 토요일에 해당하는 날인 경우에도 기간에 산입한다."
DEFINITION = "피고인은 검사에게 신청에 관한 자료(이하 “기록”이라 한다)의 목록과 심리에 필요한 다음 기록의 열람ㆍ복사를 신청할 수 있다."
LIMIT = "검사는 허용하지 아니할 이유가 있다고 인정하는 때에는 열람ㆍ복사를 거부하거나 그 범위를 제한할 수 있다."
EXCEPTION = "검사는 제2항에도 불구하고 기록의 목록에 대하여는 열람을 거부할 수 없다."
DUTY = "검사는 열람ㆍ복사를 거부하거나 그 범위를 제한하는 때에는 즉시 그 이유를 서면으로 통지하여야 한다."
WRITE = "검사는 심리에 필요한 기록의 열람·복사를 거부하거나 그 범위를 제한하는 때에는 즉시 피고인에게 그 이유를 서면으로 통지하여야 한다."
BOTH = WRITE.replace("서면으로", "서면 또는 구두의 방법으로")
LIST = "검사는 심리에 필요한 기록의 열람·복사를 거부하는 때에도 신청에 관한 기록의 목록에 대하여는 열람을 거부할 수 없다."
STAY = "항고의 제기기간 내와 그 제기가 있는 때에는 결정의 집행은 정지된다."
RULE = "항고에 있어서는 다른 특별한 규정이 없는 한, " + STAY.replace("집행은", "집행이")
ROWS = {
    "1.1": FIRST,
    "1.3": LAST,
    "2.1": DEFINITION,
    "2.2": LIMIT,
    "2.3": DUTY,
    "2.5": EXCEPTION,
    "3.0": STAY,
}


def book(rows=ROWS, docs=None):
    h = [
        dict(
            id="law",
            day="2010-01-01",
            rows={
                "cpa." + k: dict(text=v, title="기록의 열람") for k, v in rows.items()
            },
        )
    ]
    return run.core.Book(run.core.Timeline(docs or {}, DAY, [], {}), h)


def index(b):
    source = run.Index(b)
    linked = run.Linked(source, run.Aligned(source), {})
    return run.Matcher(linked, linked, {}, source.graph)


def check(raw, b=None, **kwargs):
    b = b or book()
    q = Query(raw, DAY, **kwargs)
    paths = list(statutory(q, b, tuple(b.current["rows"])))
    for p in paths:
        validate(q, p)
    return [p["truth"] for p in paths]


@pytest.mark.parametrize(
    "raw,expected",
    [
        (PERIOD, True),
        (RULE, True),
        (LIST, True),
        (WRITE, True),
        (BOTH, False),
        (PERIOD.replace("산정하며", "산정하지 않으며"), False),
        (PERIOD.replace("산입한다", "산입하지 않는다"), False),
    ],
)
def test_proof(raw, expected):
    assert check(raw) == [expected]
    for opt in ("hold", "context", "topic", "goal"):
        assert not check(raw, **{opt: "추가 조건"})


@pytest.mark.parametrize(
    "raw",
    [
        PERIOD.replace("구속기간", "상소기간"),
        PERIOD.replace("토요일", "평일"),
        PERIOD.replace("구속기간", "공소시효기간", 1),
        PERIOD.split(",")[0],
        WRITE.replace("즉시", "나중에"),
        BOTH.replace("피고인", "변호인"),
        BOTH.replace("구두", "전자문서"),
        LIST.replace("목록", "전문"),
        LIST.replace("열람을", "복사를"),
        RULE.replace("없는 한", "있는 한"),
        RULE.replace("항고", "재심", 1),
        RULE.replace("정지", "개시"),
    ],
)
def test_changed_conditions(raw):
    assert not check(raw)


@pytest.mark.parametrize(
    "key,raw",
    [
        ("1.1", PERIOD),
        ("1.3", PERIOD),
        ("2.1", LIST),
        ("2.2", LIST),
        ("2.3", WRITE),
        ("2.5", LIST),
    ],
)
def test_missing_or_flagged(key, raw):
    b = book()
    b.current["rows"]["cpa." + key]["caution"] = True
    assert not check(raw, b)
    assert not check(raw, book({k: v for k, v in ROWS.items() if k != key}))


def test_reference_identity():
    assert not check(
        LIST, book(dict(ROWS, **{"2.5": EXCEPTION.replace("제2항", "제1항")}))
    )
    assert not check(
        BOTH, book(dict(ROWS, **{"2.3": DUTY.replace("서면으로", "서면 또는 구두로")}))
    )
    assert not check(WRITE, book(dict(ROWS, **{"2.4": DEFINITION})))


def test_all_leaves_and_trace():
    b = book()
    q = Query(PERIOD, DAY)
    (p,) = statutory(q, b, tuple(b.current["rows"]))
    assert len(p["derivation"]["trace"]) == 2
    assert not conjunction(q, "two", [("a", False, p["trace"]), ("b", None, [])])
    del p["derivation"]["trace"]["last_day"]
    with pytest.raises(ValueError):
        validate(q, p)


def test_rank_equivalence():
    b = book()
    for rev in (True, False):
        search = Search(b, {}, rev)
        for raw in [
            *ROWS.values(),
            PERIOD,
            WRITE,
            BOTH,
            LIST,
            "무관",
            "제1조에 따른 초일",
        ]:
            q = Query(raw, DAY)
            rank, _ = Ranking(search, Citations(b)).compare(q)
            assert rank == search.rank(q)
        with pytest.raises(ValueError):
            scores(search, replace(q, day="2021-02-01"))
    assert top({"b": 1, "a": 1}) == ("a", "b")


def test_older_only():
    docs = {}
    for i in (1, 2):
        docs["p" + str(i)] = dict(
            day=f"201{i}-01-01",
            ref=f"201{i}도123",
            summary="서류가 필요하다.",
            issue="",
            articles="형사소송법 제1조 제1항",
            body="2011도123 참조",
            refs="",
            kind="판결",
        )
    b = book(docs=docs)
    edges = Citations(b)
    assert ("p2", "p1") in set(edges.follow(["p2"]))
    assert ("p1", "p2") not in set(edges.follow(["p1"]))
    assert ("p2", "cpa.1.1") in set(edges.follow(["p2"]))
    b.tl.held.add("2012도123")
    assert not list(edges.follow(["p2"]))


def test_audit_never_changes_ranks():
    idx = index(book())
    q = Query(RULE, DAY)
    r = idx.find(q)
    old = dict(
        query=q.key,
        claim="claim",
        rank=digest(r),
        audit=dict(state="all_retrieved", first=1, reference=digest(["cpa.3.0"])),
        licences=[],
    )
    c = dict(claim="claim", proofs=[dict(ids=["cpa.3.0"])])
    a = review(idx, q, old, c, r, ())
    stats = summary([dict(audit=a)])
    assert stats["all_retrieved"]["lost_hit"] == 1 and idx.find(q) == r
    with pytest.raises(ValueError):
        review(idx, q, old, c, (), r)
    assert profile("‘검사가’ 신청하는 때에는")["actors"] == ()


def test_integration_veto_and_conflict():
    idx = index(book())
    app = run.SyntaxEngine(idx, run.MASK)
    q = Query(BOTH, DAY)
    primary = dict(paths={"primary": [], "application": []}, stop="", detail={})
    routes = plan(q)
    extra = dict(
        paths={k: [] for k in routes if k not in primary["paths"]},
        detail=dict(routes=routes, blocked=[]),
    )
    assert app.decide(q, primary, extra)[0]["state"] == "FALSE"
    extra["detail"]["blocked"] = ["authority"]
    assert app.decide(q, primary, extra)[0]["state"] == "UNKNOWN"
    extra["detail"]["blocked"] = []
    primary["paths"]["primary"] = [
        proof(
            q.text,
            "whole_paragraph",
            True,
            [dict(day=DAY, id="a", hash=digest("other"))],
        )
    ]
    assert app.decide(q, primary, extra)[0]["state"] == "CONFLICT"


def test_no_early_key(tmp_path, monkeypatch):
    lock = tmp_path / "fake"
    lock.write_text('{"version":334}')
    (tmp_path / "lock338").write_text("{}")
    monkeypatch.setattr(score, "LOCK", lock)
    monkeypatch.setattr(score, "key_marks", lambda *_: pytest.fail("opened key"))
    with pytest.raises(ValueError, match="unregistered"):
        score.score(tmp_path, tmp_path, tmp_path)


@pytest.mark.parametrize(
    "other",
    ["다만, 구두로 갈음할 수 있다.", "검사는 그 이유를 별도로 통지하여야 한다."],
)
def test_competing_form(other):
    assert not check(BOTH, book(dict(ROWS, **{"2.6": other})))


def test_early_exclusion():
    i = index(book())
    with pytest.raises(ValueError):
        i.find(Query("", "2001-01-03"))
    with pytest.raises(ValueError):
        i.additional(Query(RULE, "2011-10-21"))
