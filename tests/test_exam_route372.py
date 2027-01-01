from types import SimpleNamespace as NS
from dataclasses import replace

import pytest

from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.route372_audit import classify, summarize
from law_rag.reasoning.route372_terms import extract
from law_rag.reasoning.route372_rank import score, expand, Ranker
from law_rag.reasoning.route372_scope import parse, compare, readings, digest
from law_rag.reasoning.route372_court import Court, lanes
from law_rag.reasoning.route372_index import Matcher, controls
from tools import run_route372 as run, score_route372 as grade

DAY = "2020-01-01"
DUTY = "검사는 기록을 접수한 경우에는 당사자에게 통지하여야 한다."
CHOICE = "피고인의 거소이면 범죄지, 현재지가 아니더라도 토지관할이 인정된다."
LIMITED = "법원의 자료신청에 대한 결정에 대한 이의신청은 법령의 위반이 있음을 이유로 하여서만 이를 할 수 있다."


@pytest.mark.parametrize(
    "changes,code",
    [
        ({"resolved": True}, "already_decided"),
        ({"scoped": True}, "context_or_task"),
        ({"paths": {"a"}}, "interpretation_recovered"),
        ({"paths": {"b"}}, "retrieval_and_interpretation"),
        ({"paths": {"c"}}, "outside_shortlist"),
        ({"blocked": True}, "source_review"),
        ({"parsed": False}, "unsupported_construction"),
        ({"nearby": True}, "incomplete_alignment"),
        ({}, "coverage_unknown"),
    ],
)
def test_audit(changes, code):
    args = dict(
        resolved=False,
        scoped=False,
        paths=set(),
        legacy={"a"},
        shortlist={"a", "b"},
        parsed=True,
        nearby=False,
        blocked=False,
    )
    assert classify(**(args | changes)) == code


def test_unique_cohort():
    r = dict(
        claim="one",
        primary_miss=True,
        low=True,
        cause="coverage_unknown",
        lanes=[],
        controls=[],
    )
    assert summarize([r])["low_overlap"] == {"coverage_unknown": 1}
    with pytest.raises(ValueError):
        summarize([r, r])


def test_expand_is_not_equivalence():
    assert "교부" in expand("송달")
    assert "@송달" in extract("교부").words
    a = extract(DUTY)
    assert score(a, a) > score(a, extract(DUTY.replace("검사", "피의자")))
    assert extract("할 수 있다").effects == extract("할 수 없다").effects
    assert compare(parse(DUTY), parse(DUTY.replace("통지", "고지"))) is None


@pytest.mark.parametrize(
    "end,expected",
    [
        ("할 의무가 있다", True),
        ("할 의무가 없다", False),
        ("할 필요는 없다", False),
        ("하여야 한다", True),
        ("해야 한다", True),
        ("할 수 있다", None),
        ("할 수 없다", None),
        ("하여서는 아니 된다", None),
    ],
)
def test_modalities(end, expected):
    claim = parse("검사는 기록을 접수한 경우, 당사자에게 통지" + end)
    got = compare(claim, parse(DUTY, authority=True))
    assert got == (None if expected is None else (expected,))


def sample():
    rows = {
        "cpa.10.1": dict(
            text="검사, 피고인 또는 변호인은 증거조사에 관하여 이의신청을 할 수 있다."
        ),
        "cpa.20.0": dict(
            title="자료신청에 대한 결정",
            text="법원은 제19조의 자료신청에 대하여 결정을 하여야 한다.",
        ),
        "cpa.30.0": dict(
            text="토지관할은 범죄지, 피고인의 주소, 거소 또는 현재지로 한다."
        ),
        "cpa.40.0": dict(text=DUTY),
    }
    rule = (
        "법 제10조제1항의 규정에 의한 이의신청은 법령의 위반이 있거나 상당하지 아니함을 이유로 하여 이를 할 수 있다. "
        "다만, 법 제20조의 규정에 의한 결정에 대한 이의신청은 법령의 위반이 있음을 이유로 하여서만 이를 할 수 있다."
    )
    version = Edition("rules", DAY, "edition", {"1.0": dict(text=rule)})
    idx = object.__new__(Matcher)
    idx.book = NS(
        day=DAY, current=dict(rows=rows), tl=NS(docs={}, held=set()), alerts={}
    )
    idx.book.law = lambda k, p, **kw: dict(
        id="cpa." + k, day=DAY, hash=digest(rows["cpa." + k]["text"])
    )
    idx.laws = {"rules": [version]}
    idx.supplement = NS(docs={}, held=set(), rank=lambda q: ())
    idx.search = NS(rank=lambda q: ())
    idx.candidates = {}
    idx.find = lambda q: idx.candidates.setdefault(q, ((), ()))
    idx.ranker = Ranker(idx)
    idx.rules = {k: tuple(readings(idx, k)) for k in idx.ranker.laws}
    idx.routed = {}
    return idx


@pytest.mark.parametrize(
    "text,kind,length",
    [(CHOICE, "alternatives", 1), (LIMITED, "limited_grounds", 3), (DUTY, "whole", 1)],
)
def test_integration(text, kind, length):
    idx = sample()
    q = Query(text, DAY)
    (p,) = idx.routed_paths(q)
    assert (
        p["truth"] is True
        and p["method"] == "routed_" + kind
        and len(p["ids"]) == length
    )
    validate(q, p)
    assert bool(idx.routed_paths(q, True)) == (kind == "whole")
    assert len(controls(idx, q, [p])) == 5
    for flag in ("goal", "topic", "hold", "context"):
        assert not idx.routed_paths(replace(q, **{flag: "x"}))


@pytest.mark.parametrize(
    "old,new",
    [
        ("거소", "현재지"),
        ("피고인", "피의자"),
        ("현재지", "발견지"),
        ("거소", "범죄지"),
        ("토지", "사물"),
        ("아니더라도", "이라면"),
    ],
)
def test_no_projection_outside_list(old, new):
    assert not sample().routed_paths(Query(CHOICE.replace(old, new), DAY))


def test_explicit_opposition():
    q = Query(CHOICE.replace("인정된다", "인정되지 않는다"), DAY)
    assert sample().routed_paths(q)[0]["truth"] is False


@pytest.mark.parametrize(
    "variant",
    [
        "future",
        "ambiguous",
        "transition",
        "caution",
        "reference",
        "actor",
        "proviso",
        "title",
    ],
)
def test_broken_links(variant):
    idx = sample()
    chain = idx.laws["rules"]
    r = chain[0].rows["1.0"]
    rows = idx.book.current["rows"]
    if variant == "future":
        chain[0] = replace(chain[0], day="2020-01-02")
    elif variant == "ambiguous":
        chain.append(replace(chain[0], source="x", rows={}))
    elif variant == "transition":
        rows["cpa.10.1"]["transition"] = True
    elif variant == "caution":
        r["caution"] = True
    elif variant == "reference":
        r["text"] = r["text"].replace("제20조", "제11조")
    elif variant == "actor":
        rows["cpa.20.0"]["text"] = rows["cpa.20.0"]["text"].replace("법원", "검사")
    elif variant == "proviso":
        r["text"] = r["text"].replace("하여서만", "하여")
    else:
        rows["cpa.20.0"]["title"] = "다른 결정"
    assert not list(readings(idx, "rules.1.0"))


def test_no_omitted_qualification_or_unlicensed_negation():
    for old, new in (
        ("하여서만", "하여"),
        ("법원", "재판장"),
        ("있다", "없다"),
        ("자료", "증거"),
    ):
        assert not sample().routed_paths(Query(LIMITED.replace(old, new), DAY))


def test_tampering():
    idx = sample()
    idx.book.current["rows"]["cpa.20.0"]["text"] = "바뀐 조문"
    with pytest.raises(ValueError):
        idx.routed_paths(Query(LIMITED, DAY))


def test_outside_shortlist_cannot_overrule_or_hide_conflict():
    paths = [dict(truth=True, ids=["a"], method="routed_whole")]
    idx = NS(examine=lambda q: ([("b", 10)], paths))
    assert Matcher.routed_paths(idx, None) == []
    paths.append(dict(truth=False, ids=["b"], method="routed_whole"))
    assert Matcher.routed_paths(idx, None) == paths


def doc():
    return dict(
        ref="2019도100",
        day=DAY,
        kind="판결",
        refs="",
        body="【이 유】\n" + DUTY,
        issue="통지의무의 범위",
        summary=DUTY,
        articles="형사소송법 제40조 제1항",
    )


@pytest.mark.parametrize(
    "extra,expected",
    [
        ("", "principle"),
        ("\n다만, 특별한 사유가 있는 경우에는 그러하지 아니하다.", "dependent"),
        ("\n그러나 구체적 사정이 있는 경우에는 달리 본다.", "dependent"),
    ],
)
def test_court_lanes(extra, expected):
    d = doc()
    d["body"] += extra
    assert list(lanes(d))[0].lane == expected


def test_application_never_substitutes_for_a_rule():
    d = doc()
    d["body"] = d["body"].replace("검사는", "이 사건에서 검사는")
    assert list(lanes(d))[0].lane == "case"


def test_holding_requires_corroboration():
    idx = sample()
    d = doc()
    idx.book.tl.docs["p"] = d
    idx.book.current["rows"]["cpa.40.1"] = dict(text=DUTY)
    assert Court(idx, parse).inspect("p")[2]
    d["summary"] = DUTY.replace("검사", "피고인")
    assert not Court(idx, parse).inspect("p")[2]
    idx.supplement.held.add(d["ref"])
    assert Court(idx, parse).inspect("p")[0] == "review"


def test_disputed(monkeypatch):
    monkeypatch.setattr(
        run.prior.Engine, "search", lambda *a: ([], dict(automatic="disputed"))
    )
    assert not object.__new__(run.Engine).search(Query(DUTY, DAY))[0]


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    target = tmp_path / "route372"
    target.mkdir()
    run.persist(target / "lock372", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


def test_tied_rank_is_independent_of_input_order():
    idx = sample()
    rows = idx.book.current["rows"]
    for n in range(50, 85):
        rows[f"cpa.{n}.0"] = dict(text=DUTY)
    q = Query(DUTY, DAY)
    first = Ranker(idx).rank(q)
    idx.book.current["rows"] = dict(reversed(list(rows.items())))
    last = Ranker(idx).rank(q)
    assert first == last and len(first) == 24
    assert [key for key, _ in first] == sorted(key for key, _ in first)


def test_found_beyond_shortlist_is_only_diagnostic():
    idx = sample()
    idx.ranker.rank = lambda q: idx.find(q) and (("cpa.30.0", 100),)
    q = Query(DUTY, DAY)
    idx.find(q)
    assert not idx.routed_paths(q)
    row = idx.audit(q, dict(claim="a", state="UNKNOWN"), {"dice": 3700})
    assert row["cause"] == "outside_shortlist" and row["low"]


@pytest.mark.parametrize("name", ["different", "linked"])
def test_freeze_rejects_divergence_or_shared_file(tmp_path, name):
    year = next(iter(run.DAYS))
    a, b = (
        tmp_path / "route372" / mode / f"route{year}" for mode in ("normal", "reverse")
    )
    for file in (a, b):
        file.parent.mkdir(parents=True)
    a.write_text("{}")
    if name == "different":
        b.write_text('{"extra":1}')
    else:
        b.hardlink_to(a)
    with pytest.raises(ValueError, match="invalid replay"):
        run.freeze(tmp_path)
