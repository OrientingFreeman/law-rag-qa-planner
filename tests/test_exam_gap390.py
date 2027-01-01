from dataclasses import replace
from types import SimpleNamespace as NS
import pytest
from law_rag.reasoning.compound_sources import Book
from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.dep384_sources import Evidence
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.gap390_index import Matcher, Alignment, merge
from law_rag.reasoning.gap390_retrieve import Sections, shingles
from law_rag.reasoning.gap390_screen import inspect
from law_rag.reasoning.gap390_scope import REVIEWED, digest
from law_rag.reasoning.gap390_audit import summarize, diagnostic
from tools import run_gap390 as run, score_gap390 as grade

DAY = "2020-01-01"
LAW = "법원은 제3조의 심리신청에 대하여 결정을 하여야 하며 직권으로 증거조사를 할 수 있다."
CLAIM = "법원의 직권에 의한 증거조사는 허용된다."
JURY = "국민참여재판에서 "
RULE = "기록이 도착한 경우에는 검사는 피고인에게 서류를 송달하여야 한다."
OLD = dict(target=True, claim="test", formula=True, state="missing")


def build(law=LAW, docs=None, version=None):
    idx = object.__new__(Matcher)
    idx.book = Book(
        NS(docs=docs or {}, held=set(), edges=[], day=DAY),
        [dict(day=DAY, id="v", rows={"cpa.295.0": dict(text=law)})],
    )
    idx.laws = {"jury": [version]} if version else {}
    idx.supplement = NS(held=set(), docs={})
    idx.semantic = Evidence(idx)
    idx.candidates = {}

    def rank(q):
        idx.candidates[q] = ((), ())
        return ()

    idx.ranker = NS(rank=rank)
    idx.sections = Sections(idx)
    idx.discoveries = {}
    idx.alignment = Alignment(idx, True)
    idx.general = Alignment(idx, False)
    return idx


def edition(monkeypatch):
    v = Edition(
        "jury",
        DAY,
        "fixture",
        {
            "4.0": dict(
                text="국민참여재판에 관하여 이 법에 특별한 규정이 없는 때에는 「법원조직법」ㆍ「형사소송법」 등 다른 법령을 적용한다."
            ),
            "43.0": dict(
                text="국민참여재판에는 「형사소송법」 제286조의2를 적용하지 아니한다."
            ),
        },
    )
    monkeypatch.setitem(REVIEWED, (v.day, v.source), digest(v.rows))
    return v


def outcome(idx, text=CLAIM):
    return idx.alignment.evaluate(Query(text, DAY))[-1]


@pytest.mark.parametrize(
    "raw,expected",
    [
        (CLAIM, True),
        (CLAIM.replace("허용된다", "허용되지 않는다"), False),
        ("법원은 직권으로 증거조사를 할 수 없다.", False),
        ("법원의 직권 증거조사가 허용되지 아니한다.", False),
        ("법원이 직권으로 증거조사할 수 있다.", True),
    ],
)
def test_permission(raw, expected):
    p = outcome(build(), raw)
    assert p["truth"] is expected and p["ids"] == ["cpa.295.0"]
    validate(Query(raw, DAY), p)


@pytest.mark.parametrize(
    "change", ["검사의", "판사의", "재판장의", "법원만의", "상급법원의", "피고인의"]
)
def test_actor(change):
    assert not outcome(build(), CLAIM.replace("법원의", change))


@pytest.mark.parametrize(
    "prefix",
    [
        "다만, ",
        "오직 ",
        "반드시 ",
        "다음날부터 ",
        "증인이 있는 경우에는 ",
        JURY,
        "배심원에게 ",
        "공판준비절차에서 ",
    ],
)
def test_limits(prefix):
    assert not outcome(build(), prefix + CLAIM)


@pytest.mark.parametrize(
    "law",
    [
        "필요한 경우에는 " + LAW,
        LAW + " 다만, 긴급한 때에는 예외로 한다.",
        LAW.replace("직권", "신청"),
        LAW.replace("증거조사", "증인신문"),
        LAW.replace("하며", "한 때에 한하여"),
        LAW.replace("할 수 있다", "하여야 한다"),
        LAW.replace("하며", "하며 재판장은"),
    ],
)
def test_dependent_or_wrong_modality(law):
    assert not outcome(build(law))


def test_scope_requires_both_statutes_and_exclusion_screen(monkeypatch):
    v = edition(monkeypatch)
    idx = build(version=v)
    q = Query(JURY + CLAIM, DAY)
    assert not idx.general.evaluate(q)[-1]
    p = idx.alignment.evaluate(q)[-1]
    assert p["truth"] and set(p["ids"]) == {"cpa.295.0", "jury.4.0", "jury.43.0"}
    assert not outcome(idx, JURY + CLAIM.replace("허용된다", "허용되지 않는다"))[
        "truth"
    ]
    v.rows["7.0"] = dict(text="추가된 예외")
    assert not outcome(idx, q.text)


@pytest.mark.parametrize(
    "change",
    [
        "partial",
        "other",
        "future",
        "tie",
        "transition",
        "excluded",
        "no_rule",
        "no_authority",
    ],
)
def test_fail_closed(monkeypatch, change):
    v = edition(monkeypatch)
    if change == "partial":
        v = replace(v, partial=True)
    if change == "other":
        v = replace(v, source="other")
    if change == "future":
        v = replace(v, day="2030-01-01")
    if change == "no_rule":
        del v.rows["4.0"]
    if change == "excluded":
        v.rows["43.0"]["text"] = "제295조를 적용하지 아니한다."
    if change == "transition":
        v.rows["4.0"]["transition"] = True
    if change in {"excluded", "transition"}:
        monkeypatch.setitem(REVIEWED, (v.day, v.source), digest(v.rows))
    idx = build(version=v)
    if change == "tie":
        idx.laws["jury"].append(replace(v, source="other", rows={}))
    if change == "no_authority":
        idx.book.current["rows"].clear()
    assert not outcome(idx, JURY + CLAIM)


def court():
    return dict(
        day=DAY,
        ref="2019도100",
        kind="판결",
        refs="",
        summary="[1] " + RULE,
        issue="[1] 서류 송달 의무",
        articles="[1] 형사소송법 제295조",
        body="【이 유】\n" + RULE,
    )


def test_new_court_passage_and_revalidation():
    d = court()
    idx = build(docs={"p1": d})
    q = Query(RULE, DAY)
    assert not idx.semantic.evaluate(q)[-1]
    assert set(outcome(idx, RULE)["ids"]) == {"cpa.295.0", "p1"}
    row = idx.report(q, OLD)
    assert row["stage"] == "proved" and not row["legacy"] and row["controls"] == 4
    d["body"] += " 수정"
    with pytest.raises(ValueError):
        outcome(idx, RULE)


@pytest.mark.parametrize(
    "change,reason",
    [
        ("summary", "no_matching_summary"),
        ("held", "review"),
        ("history", "predates_history"),
        ("case", "no_independent_principle"),
        ("articles", "citation_scope"),
        ("citation", "continuity"),
        ("other", "corroboration_or_form"),
    ],
)
def test_issue_not_authority(change, reason):
    d = court()
    d["issue"] = "[1] " + RULE
    if change == "summary":
        d["summary"] = ""
    if change == "case":
        d["body"] = "【이 유】\n이 사건에서 " + RULE
    if change == "history":
        d["day"] = "2019-01-01"
    if change == "articles":
        d["articles"] = "형법 제1조"
    if change == "citation":
        d["articles"] = "형사소송법 제999조"
    if change == "other":
        d["body"] = "【이 유】\n" + RULE.replace("검사는", "법원은")
    idx = build(docs={"p": d})
    if change == "held":
        idx.book.tl.held.add(d["ref"])
    assert not outcome(idx, RULE)
    row = idx.report(Query(RULE, DAY), OLD)
    assert row["stage"] == "source_gate" and row["best"] == reason


def test_order_and_deduplication():
    docs = {k: court() for k in ("p2", "p1")}
    a, b = (build(docs=dict(group)) for group in (docs.items(), reversed(docs.items())))
    hits = a.sections.rank(RULE, {"p2"})
    assert hits == b.sections.rank(RULE, {"p2"})
    assert [h.key for h in hits] == ["p1", "p2"]
    assert [h.legacy for h in hits] == [False, True]
    assert shingles(CLAIM) == shingles(CLAIM.replace("허용된다", "허용되지 않는다"))
    with pytest.raises(ValueError):
        inspect(a, [replace(hits[0], stamp="changed")])


def test_audit():
    no = diagnostic(OLD, [], [], [], 0)
    assert no["stage"] == "no_anchor"
    hit = build(docs={"p": court()}).sections.rank(RULE, set())
    aligned = diagnostic(dict(OLD, claim="b"), hit, ["comparable"], [], 0)
    assert summarize([no, aligned])["stages"] == {"no_anchor": 1, "alignment": 1}
    with pytest.raises(ValueError):
        summarize([no, no])
    with pytest.raises(ValueError):
        diagnostic(OLD, hit, [], [], 0)


@pytest.mark.parametrize("state", ["conflict", "restriction", "bound"])
def test_vetoes(state):
    row = state, True, ({"id": "one"},), ("text",)
    next_row = merge(row, [(False, ({"id": "two"},), "official_power")], True)
    assert next_row[0] == ("conflict" if state == "bound" else state)


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    out = tmp_path / "gap390"
    out.mkdir()
    run.persist(out / "lock390", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


@pytest.mark.parametrize("connector", ["그리고", "또는"])
def test_incomplete_propositions_are_never_projected(connector):
    idx = build()
    q = Query(CLAIM + " " + connector + " 검사는 자료를 열람할 수 있다.", DAY)
    state, formula, rows, p = idx.alignment.evaluate(q)
    assert formula and state == "missing" and not p
    assert [r[0] for r in rows] == ["bound", "missing"]


@pytest.mark.parametrize("flag", ["hold", "topic", "context", "goal"])
def test_isolated_respects_scope(flag):
    from law_rag.reasoning.integrated274_routes import plan

    q = Query(CLAIM, DAY)
    reader = build().alignment
    app = run.Isolated(NS(semantic=reader))
    existing = dict(paths={"primary": [{"truth": False}]}, stop="proved")
    extra = dict(detail=dict(routes=plan(q), blocked=[]))
    assert app.decide(q, existing, extra)[0]["state"] == "TRUE"
    extra["detail"]["blocked"] = ["history"]
    assert app.decide(q, existing, extra)[0]["state"] == "UNKNOWN"
    assert reader.evaluate(replace(q, **{flag: "review"}))[0] == "scope"


def test_exclusion_by_arm(monkeypatch):
    idx = build(version=edition(monkeypatch))
    app = object.__new__(run.Engine)
    app.registry = idx
    for name in ("full", "augmented", "standalone", "reduced"):
        app.arm = name
        assert bool(app.reader.evaluate(Query(JURY + CLAIM, DAY))[-1]) == (
            name != "reduced"
        )
    monkeypatch.setattr(
        run.prior.prior.Engine, "search", lambda *args: ([], dict(automatic="disputed"))
    )
    app.arm = "full"
    assert not app.search(Query(JURY + CLAIM, DAY))[0]


@pytest.mark.parametrize("same", [False, True])
def test_bad_pair(tmp_path, same):
    year = next(iter(run.DAYS))
    a, b = [tmp_path / "gap390" / m / f"gap{year}" for m in ("normal", "reverse")]
    for path in (a, b):
        path.parent.mkdir(parents=True)
    a.write_text("{}")
    if same:
        b.hardlink_to(a)
    else:
        b.write_text('{"different":true}')
    with pytest.raises(ValueError, match="invalid replay"):
        run.freeze(tmp_path)
