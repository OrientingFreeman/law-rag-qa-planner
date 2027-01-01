from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS

import pytest

from law_rag.reasoning.dep384_audit import blockers, summarize
from law_rag.reasoning.dep384_morph import segment, dependencies
from law_rag.reasoning.dep384_events import events, ordered
from law_rag.reasoning.dep384_logic import compile_text, digest
from law_rag.reasoning.dep384_sources import Evidence, combine
from law_rag.reasoning.dep384_index import Isolated, Matcher
from law_rag.reasoning.compound_sources import Book
from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.integrated274_routes import plan
from tools import run_dep384 as run, score_dep384 as grade

DAY = "2020-01-01"
A = "검사는 피고인에게 서류를 송달하여야 한다."
B = "변호인은 자료를 열람할 수 없다."
PAIR = "검사는 피고인에게 서류를 송달하여야 하며 변호인은 자료를 열람할 수 없다."
G = "기록이 도착한 경우에는 "
H = "신청이 있는 때에는 "


def corpus(*texts, docs=None, laws=None):
    rows = {f"cpa.{i}.1": dict(text=t) for i, t in enumerate(texts, 1)}
    timeline = NS(docs=docs or {}, day=DAY, held=set(), edges=[])
    book = Book(timeline, [dict(id="v", day=DAY, rows=rows)])
    idx = object.__new__(Matcher)
    idx.book = book
    idx.laws = laws or {}
    idx.supplement = NS(held=set(), docs={})
    idx.candidates = {}

    def rank(q):
        idx.candidates[q] = ((), tuple(timeline.docs))
        return ()

    idx.ranker = NS(rank=rank)
    idx.semantic = Evidence(idx)
    return idx


def evaluate(idx, s):
    return idx.semantic.evaluate(Query(s, DAY))


def test_markers():
    assert "named_scenario" in blockers("甲의 집에서 乙이 진술한 경우에도 금지된다.")
    assert "multiple_guards" in blockers(G + H + A)
    assert blockers("“공개된 사건")[0] == "unbalanced"
    with pytest.raises(ValueError):
        summarize([dict(claim="a")] * 2)


@pytest.mark.parametrize(
    "word,relation",
    [
        ("검사는", "topic"),
        ("법원이", "subject"),
        ("서류를", "object"),
        ("피고인에게", "recipient"),
        ("다음날부터", "start"),
        ("검사에게서", "source"),
        ("변호인의", "genitive"),
        ("공판기일에서", "setting"),
        ("직권으로", "means"),
        ("없으나", "join"),
        ("경우에만", "necessary"),
        ("있다", "finite"),
    ],
)
def test_longest_suffix(word, relation):
    stem, suffix, rel = segment(word)
    assert rel == relation and stem + suffix == word


def test_offsets_and_arcs():
    s = "  검사가 기록을 접수한 경우에는 법원은 즉시 피고인에게 서류를 송달하여야 한다."
    arcs, frames = events(s)
    assert len(frames) == 2
    for i, a in enumerate(arcs):
        assert s[a.start : a.end] == a.stem + a.suffix
        seen = set()
        while i != -1:
            assert i not in seen
            seen.add(i)
            i = arcs[i].head
    assert sum(a.head == -1 for a in arcs) == 1
    assert {"actor", "object"} <= {r for r, _, _ in frames[0].arguments}
    assert {"time", "recipient", "actor", "object"} <= {
        r for r, _, _ in frames[-1].arguments
    }
    assert not dependencies("“검사는 기록을 보관한다.")


@pytest.mark.parametrize(
    "raw",
    [
        "서류를",
        "법원은 검사가 서류를",
        "법원은 제출한 서류를",
        "법원은 영장을 서류를",
        "법원은 서류만을",
        "검사는 이를",
        "법원은 모든 서류를",
    ],
)
def test_no_lost_modifier(raw):
    assert not ordered(raw)


def test_role_order_and_date():
    idx = corpus(A)
    for q in (
        A,
        "피고인에게 서류를 검사가 송달해야 한다.",
        "검사가 서류를 피고인에게 송달할 의무가 있다.",
    ):
        status, _, _, p = evaluate(idx, q)
        assert status == "proved" and p["truth"]
        validate(Query(q, DAY), p)
    for q in (
        "법원은 피고인에게 서류를 송달해야 한다.",
        A.replace("에게", "에게는"),
        A.replace("피고인", "변호인"),
        A.replace("송달", "교부"),
        "직권으로 " + A,
        "즉시 " + A,
    ):
        assert not evaluate(idx, q)[-1]
    with pytest.raises(ValueError):
        idx.semantic.evaluate(Query(A, "2019-01-01"))


@pytest.mark.parametrize(
    "text",
    [
        "다만, " + A,
        "(" + B,
        "“" + B + "”",
        "이 사건에서 " + A,
        "전항의 경우에는 " + B,
        A + B,
    ],
)
def test_unlicensed(text):
    assert not compile_text(text)


def test_guard_direction():
    idx = corpus(G + H + A)
    assert evaluate(idx, G + H + A)[-1]["truth"]
    for s in (A, H + G + A, G + A, G.replace("경우에는", "경우에만") + H + A):
        assert not evaluate(idx, s)[-1]
    s = G.replace("경우에는", "경우에만") + B
    assert evaluate(corpus(s), s.replace("없다", "있다"))[0] == "restriction"


@pytest.mark.parametrize(
    "a,b", [(x, y) for x in (True, False, None) for y in (True, False, None)]
)
def test_all_literals_before_answer(a, b):
    laws = []
    if a is not None:
        laws.append(A if a else A.replace("하여야 한다", "할 필요가 없다"))
    if b is not None:
        laws.append(B if b else B.replace("없다", "있다"))
    idx = corpus(*laws)
    for text, value in ((PAIR, a and b), (A + " 또는 " + B, a or b)):
        status, formula, rows, p = evaluate(idx, text)
        assert len(rows) == 2
        if None in (a, b):
            assert status == "missing" and not p
        else:
            assert p["truth"] is value and len(p["derivation"]["trace"]) == 2
            validate(Query(text, DAY), p)
            with pytest.raises(ValueError):
                combine(Query(text, DAY), formula, rows[:1])


def test_ambiguity_and_opposition():
    idx = corpus(B, B.replace("없다", "있다"), B)
    assert evaluate(idx, B)[0] == "conflict"
    assert evaluate(corpus(A + " 또는 " + B), B)[0] == "missing"
    assert evaluate(corpus(A), A.replace("하여야 한다", "할 수 있다"))[0] == "missing"


def test_edition_and_source_tampering():
    idx = corpus(A)
    idx.book.current["rows"]["cpa.1.1"]["text"] = B
    with pytest.raises(ValueError):
        evaluate(idx, A)
    for family, day in (("jury", DAY), ("rules", "2021-01-01")):
        v = Edition(family, day, "v", {"5.0": dict(text=A)})
        assert not evaluate(corpus(laws={family: [v]}), A)[-1]


def test_integrity():
    p = deepcopy(evaluate(corpus(A, B), PAIR)[-1])
    p["derivation"]["trace"].popitem()
    with pytest.raises(ValueError):
        validate(Query(PAIR, DAY), p)


PRINCIPLE = G + A


def opinion():
    return dict(
        day=DAY,
        ref="2019도100",
        kind="판결",
        refs="",
        summary=PRINCIPLE,
        issue="송달 의무",
        articles="형사소송법 제1조 제1항",
        body="【이 유】\n" + PRINCIPLE,
    )


def test_court():
    d = opinion()
    idx = corpus(B, docs={"p": d})
    assert set(evaluate(idx, PRINCIPLE)[-1]["ids"]) == {"p", "cpa.1.1"}
    d["body"] = "【이 유】\n" + B
    with pytest.raises(ValueError):
        evaluate(idx, PRINCIPLE)


@pytest.mark.parametrize(
    "reason", ["later", "headnote", "application", "adverse", "limit", "citation"]
)
def test_court_veto(reason):
    d = opinion()
    if reason == "later":
        d["day"] = "2021-01-01"
        with pytest.raises(ValueError, match="future judgment"):
            corpus(B, docs={"p": d})
        return
    if reason == "headnote":
        d["summary"] = B
    if reason == "application":
        d["body"] = "【이 유】\n이 사건에서 " + PRINCIPLE
    if reason == "limit":
        d["body"] += "\n다만, 다른 경우에는 예외로 한다."
    if reason == "citation":
        d["articles"] = "형사소송법 제9조"
    idx = corpus(B, docs={"p": d})
    if reason == "adverse":
        idx.supplement.held.add(d["ref"])
    assert not evaluate(idx, PRINCIPLE)[-1]


def test_isolated_never_consumes_sibling_or_old_proofs():
    q = Query(A, DAY)
    old = dict(paths={"primary": [{"truth": False}]}, stop="")
    extra = dict(
        paths={"opinion": [{"truth": True}]}, detail=dict(routes=plan(q), blocked=[])
    )
    assert Isolated(corpus()).decide(q, old, extra)[0]["state"] == "UNKNOWN"
    app = Isolated(corpus(A))
    assert app.decide(q, old, extra)[0]["state"] == "TRUE"
    extra["detail"]["blocked"] = ["history"]
    assert app.decide(q, old, extra)[0]["state"] == "UNKNOWN"
    for key in ("hold", "topic", "context", "goal"):
        assert app.index.semantic.evaluate(replace(q, **{key: "x"}))[0] == "scope"


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    target = tmp_path / "dep384"
    target.mkdir()
    run.persist(target / "lock384", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


@pytest.mark.parametrize(
    "stem,expected",
    [
        ("반환하여야 하며", "반환하여야 한다"),
        ("반환해야 하고", "반환하여야 한다"),
        ("반환할 수 있고", "반환할 수 있다"),
        ("반환할 수 없으며", "반환할 수 없다"),
        ("반환이 허용되며", "반환이 허용된다"),
        ("반환이 인정되나", None),
    ],
)
def test_conjunct_inflection(stem, expected):
    left = "검사는 서류를 "
    parsed = compile_text(left + stem + " " + B)
    if expected is None:
        assert not parsed
    else:
        assert next(parsed.effects[0].keys()) == next(
            compile_text(left + expected).effects[0].keys()
        )


def test_paired_mutations():
    from law_rag.reasoning.dep384_index import check_permutations

    idx = corpus(A, B)
    a = check_permutations(idx)
    assert a["counts"] == dict(pairs=2, affirmed=2, refuted=2)
    idx.semantic.facts = dict(reversed(list(idx.semantic.facts.items())))
    assert a == check_permutations(idx)


@pytest.mark.parametrize("mode", ["unbalanced", "topic", "goal", "context", "hold"])
def test_diagnostic_preserves_restrictions(mode):
    idx = corpus(A)
    base = Query(A, DAY)
    q = (
        replace(base, text="“" + A)
        if mode == "unbalanced"
        else replace(base, **{mode: "review"})
    )
    result = idx.inspect_structure(
        q, dict(claim=q.key, target=False, state="unsupported")
    )
    assert result["state"] in ("scope", "unsupported") and not result["target"]


@pytest.mark.parametrize("shared", [False, True])
def test_replay_divergence(tmp_path, shared):
    y = next(iter(run.DAYS))
    p, q = [tmp_path / "dep384" / mode / f"dep{y}" for mode in ("normal", "reverse")]
    for x in (p, q):
        x.parent.mkdir(parents=True)
    p.write_text("{}")
    if shared:
        q.hardlink_to(p)
    else:
        q.write_text('{"changed":true}')
    with pytest.raises(ValueError, match="invalid replay"):
        run.freeze(tmp_path)


def test_preexisting_dispute_survives(monkeypatch):
    monkeypatch.setattr(
        run.prior.Engine, "search", lambda *args: ([], dict(automatic="disputed"))
    )
    app = object.__new__(run.Engine)
    app.registry = corpus(A)
    assert app.search(Query(A, DAY))[0] == []


def test_generalized_conflict_veto(monkeypatch):
    monkeypatch.setattr(
        run.prior.Engine, "decide", lambda *args: (dict(state="TRUE"), {})
    )
    app = object.__new__(run.Engine)
    app.registry = corpus(B, B.replace("없다", "있다"))
    result, log = app.decide(Query(B, DAY), {}, {})
    assert (
        result["state"] == "CONFLICT"
        and result["review"]
        and log["stop"] == "dependency_conflict"
    )
