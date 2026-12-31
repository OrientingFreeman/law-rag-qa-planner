"""Synthetic evidence. No private prompts, answers or inference runtime required."""

from dataclasses import replace
import pytest

from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.propose316_local import (
    prompt,
    choose,
    decode,
    Reader,
    MODELS,
    RUNTIME,
)
from law_rag.reasoning.propose316_plan import packet, select, titles
from law_rag.reasoning.propose316_extract import expected, parse_record, extract
from law_rag.reasoning.propose316_gate import verify
from law_rag.reasoning.propose316_engine import (
    build,
    readings,
    propose,
    ARMS,
    ceiling,
)
from law_rag.reasoning.propose316_concepts import Vocabulary
from tools.run_propose316 import core, digest, Index, Linked, Aligned, library, editions
from tools.score_propose316 import diagnostics

DAY = "2019-06-01"
S = "검사는 가상신청증빙문서를 지정된 기관에 제출할 수 있다."
REF = "형사소송법 제100조 제1항"


def make(refs="[1] " + REF, text=S, raw=S, history=None, peer=None):
    doc = dict(
        ref="2015도100",
        day="2015-01-01",
        kind="판결",
        body="【이 유】\n" + raw,
        summary="",
        articles=refs,
        issue="",
        refs="",
    )
    docs = {"p10000": doc}
    if peer:
        docs["p10001"] = dict(
            doc,
            ref="2016도120",
            day="2016-01-01",
            body="판결\n" + doc["body"],
            summary=S,
            articles=REF,
            **peer,
        )
    rows = {
        "cpa.100.1": dict(text=text, title="문서 제출", caution=False),
        "cpa.101.1": dict(text="가상.", title="임의동행", caution=False),
        "cpa.102.1": dict(text="증명력", title="심리 범위", caution=False),
    }
    h = [dict(day="2011-01-01", id="edition", rows=rows)]
    if history:
        h.append(
            dict(
                day="2018-01-01",
                id="second",
                rows={**rows, "cpa.100.1": dict(rows["cpa.100.1"], text=history)},
            )
        )
    source = Index(core.Book(core.Timeline(docs, DAY, [], {}), h))
    law_book = library(editions(h, {}, {}), DAY)
    idx = Linked(source, Aligned(source), law_book)
    row = next(r for r, _ in idx.reviews if r.r.key == "p10000")
    names = titles(idx.book)
    key, task = packet(row, idx.book, names)
    return idx, source.graph, law_book, row, names, key, task


def candidate(idx, row, task, labels):
    r = row.r
    return extract(idx.book.tl.docs[r.key], (r.start, r.end), task, labels)


def test_qualified_proof():
    idx, graph, laws, row, names, k, t = make()
    assert not idx.prove(Query(S, DAY))[0]
    labels = (*expected(row.p), "100")
    views, checks = build(idx, graph, laws, {k: t}, {k: dict.fromkeys(ARMS, labels)})
    assert checks["decisions"][k]["outcomes"]["2b"]["state"] == "accepted"
    assert not idx.prove(Query(S, DAY))[0]
    for method in (*ARMS, "cascade", "consensus"):
        paths, why = views[method].prove(Query(S, DAY))
        assert len(paths) == 1 and why == "proved"
        units = paths[0]["trace"]
        assert units[0]["corroboration"] == "statute" and units[1]["history"]
        assert units[0]["binding"]["source"] == "proposal"
        assert (
            views[method].prove(Query(S.replace("수 있다", "수 없다"), DAY))[0][0][
                "truth"
            ]
            is False
        )
        assert not views[method].prove(Query(S, DAY, context="추가"))[0]
    assert diagnostics(checks)["best_reachable"] == {"accepted": 1}


def trace(task, labels=(1, 1, 1)):
    return dict(
        prompt=task["prompt"],
        tokens=125,
        logits=[[int(i == x) for i in range(4)] for x in labels],
    )


@pytest.mark.parametrize(
    "row",
    [
        [0, 0, 1],
        [0, 0, 1, 0, 0],
        [1, 2, None, 3],
        [0, True, 2, 3],
        [0, 0, float("inf"), 1],
        [1, 2, float("nan"), 1],
    ],
)
def test_invalid_logit(row):
    with pytest.raises(ValueError):
        choose(row)


def test_tie_abstains_and_digit_maps_to_licensed_title():
    *_, t = make()
    assert choose([1, 2, 3, 3]) == 0
    assert parse_record(t, trace(t, (2, 3, 0))) == (2, 3, "")
    assert parse_record(t, trace(t, (1, 2, 3))) == (1, 2, t["options"][2])
    assert decode(t["text"], t["titles"], trace(t)) == (1, 1, 1)
    with pytest.raises(ValueError):
        parse_record(dict(t, answer=2), trace(t))
    with pytest.raises(ValueError):
        parse_record(dict(t, options=["100"] * 3), trace(t))


@pytest.mark.parametrize(
    "change",
    [
        dict(logits=[[1, 2, 3, 4]]),
        dict(prompt="wrong"),
        dict(tokens=True),
        dict(tokens=3072),
        dict(text="extra"),
    ],
)
def test_unbound_model_result(change):
    *_, t = make()
    with pytest.raises(ValueError):
        parse_record(t, dict(trace(t), **change))


@pytest.mark.parametrize("bad", ["", " ", "<|im_end|>", "z|>", "<|x"])
def test_template_control_characters(bad):
    with pytest.raises(ValueError):
        prompt(bad, ["a", "b", "c"])
    with pytest.raises(ValueError):
        prompt(S, ["a", "b", bad])


def test_unknown_model(tmp_path):
    with pytest.raises(ValueError):
        Reader(tmp_path, "unknown", 4)


@pytest.mark.parametrize(
    "change",
    [
        dict(threads=0),
        dict(plan="other"),
        dict(weights="other"),
        dict(runtime="old"),
        dict(records={}),
        dict(model="9b"),
    ],
)
def test_trace_coverage_and_identity(change):
    *_, k, t = make()
    plan = {k: t}
    traces = {
        m: dict(
            threads=4,
            model=m,
            runtime=RUNTIME,
            weights=MODELS[m].SHA256,
            plan=digest(plan),
            records={k: trace(t)},
        )
        for m in ARMS
    }
    assert readings(plan, traces)[k]["2b"] == (1, 1, t["options"][0])
    traces["2b"].update(change)
    with pytest.raises(ValueError):
        readings(plan, traces)


@pytest.mark.parametrize(
    "labels,why",
    [
        ((0, 1, "100"), "abstain"),
        ((1, 0, "100"), "abstain"),
        ((1, 1, ""), "abstain"),
        ((3, 1, "100"), "structure"),
        ((1, 2, "100"), "structure"),
        ((1, 1, "101"), "unlisted"),
    ],
)
def test_no_model_override(labels, why):
    idx, g, l, row, n, k, t = make()
    obj = candidate(idx, row, t, labels)
    assert verify(idx, row, t, obj, n, l, g) == (why, [])


@pytest.mark.parametrize(
    "labels", [(False, 1, "100"), (1, 5, "100"), (1, 1, "100.1"), (1, "1", "100")]
)
def test_unlicensed(labels):
    idx, _, _, r, _, _, t = make()
    with pytest.raises(ValueError):
        candidate(idx, r, t, labels)


def test_masked_is_control_only():
    idx, g, l, row, n, k, t = make(raw=REF + "에 따라 " + S)
    assert (
        t["kind"] == "masked" and "[법조문]" in t["text"] and "제100조" not in t["text"]
    )
    labels = (1, 1, "100")
    with pytest.raises(ValueError):
        candidate(idx, row, t, labels)
    views, checks = build(idx, g, l, {k: t}, {k: dict.fromkeys(ARMS, labels)})
    assert all(not v.index for v in views.values())
    assert verify(idx, row, t, None, n, l, g) == ("not_eligible", [])
    stats = diagnostics(checks)["masked"]
    assert stats["2b"]["article_correct"] == 1 and stats["2b"]["article_wrong"] == 0
    assert not checks["sweep"]


def test_prediction_isolation():
    idx, g, l, row, n, k, t = make()
    a, b = (1, 1, "101"), (1, 1, "100")
    views, checks = build(idx, g, l, {k: t}, {k: {"2b": a, "9b": b}})
    assert len(views["9b"].index) == 1
    assert all(not views[m].index for m in ("2b", "cascade", "consensus"))
    assert checks["decisions"][k]["outcomes"]["consensus"]["state"] == "abstain"
    small = (1, 1, "")
    assert propose(t, Vocabulary(idx.book), {"2b": small, "9b": b})["cascade"] == b
    with pytest.raises(ValueError):
        build(idx, g, l, {k: t}, {})
    with pytest.raises(ValueError):
        select(idx)


def test_history_and_corroboration():
    for kwargs, why in [
        (dict(history=S.replace("있다", "없다")), "wording"),
        (dict(text=S.replace("검사", "피해자")), "no_independent_support"),
        (
            dict(refs="[1] " + REF + ", 제101조 제1항", text="가상."),
            "no_independent_support",
        ),
        (dict(text="문서 제출.", peer=dict(issue="다른 쟁점")), "accepted"),
    ]:
        idx, g, l, r, n, k, t = make(**kwargs)
        obj = candidate(idx, r, t, (1, 1, "100"))
        status, units = verify(idx, r, t, obj, n, l, g)
        assert status == why
        if units:
            assert units[0]["corroboration"] == "other_holding"
            assert len({u["id"] for u in units if "document" in u}) == 2


def test_co_citation_alone_cannot_meet_support():
    idx, g, l, r, n, k, t = make(refs="[1] " + REF + ", 제101조 제1항")
    obj = candidate(idx, r, t, (1, 1, "101"))
    assert verify(idx, r, t, obj, n, l, g) == ("no_independent_support", [])


@pytest.mark.parametrize(
    "change",
    [
        dict(document="x"),
        dict(fields={}),
        dict(span=(1, 3)),
        dict(raw_hash="x"),
        dict(source="x"),
    ],
)
def test_tamper_evidence(change):
    idx, g, l, r, n, k, t = make()
    obj = candidate(idx, r, t, (1, 1, "100"))
    with pytest.raises(ValueError):
        verify(idx, r, t, replace(obj, **change), n, l, g)
    with pytest.raises(ValueError):
        verify(
            idx, r, dict(t, options=t["options"][1:] + t["options"][:1]), obj, n, l, g
        )


def test_invalidated_after_extraction():
    idx, g, l, r, n, k, t = make()
    obj = candidate(idx, r, t, (1, 1, "100"))
    assert verify(idx, r, t, obj, n, {}, g) == ("unavailable", [])
    assert verify(idx, r, t, obj, n, l, make()[1]) == ("authority", [])
    doc = idx.book.tl.docs[r.r.key]
    doc["day"] = "2024-01-01"
    assert verify(idx, r, t, obj, n, l, g) == ("authority", [])
    doc["day"] = r.r.day
    doc["body"] = doc["body"].replace("검사", "판사")
    with pytest.raises(ValueError):
        verify(idx, r, t, obj, n, l, g)


def test_ontology_is_dated_and_distinctions_do_not_supply_title():
    idx, *_ = make()
    book = idx.book
    book.current["rows"].update(
        {
            "cpa.246.0": dict(text="공소는 검사가 제기한다."),
            "cpa.308.0": dict(text="증명력"),
        }
    )
    v = Vocabulary(book)
    t = dict(
        text="기소에 관한 판시.",
        options=["246", "100", "308"],
        titles=["임의동행", "공판기일", "재심"],
    )
    assert v.propose(t)[2] == "246"
    t["text"] = "증거능력에 관한 판단."
    assert v.hints(t)["edges"][0]["kind"] == "distinct"
    assert not v.propose(t)[2]
    book.current["day"] = "2024-01-01"
    with pytest.raises(ValueError):
        Vocabulary(book)


@pytest.mark.parametrize(
    "states,why",
    [
        (["unlisted", "ambiguous"], "unbound"),
        (["unlisted", "wording"], "history_blocked"),
        (["no_edition", "no_independent_support"], "lacks_support"),
        (["no_independent_support", "accepted"], "accepted"),
    ],
)
def test_diagnostic_ceiling(states, why):
    assert ceiling(states) == why


def test_reachability_does_not_assign_truth():
    from tools.run_propose316 import reach, claim

    key = claim(S).key
    q = Query(S, DAY)
    same = Query(S.replace("수 있다", "수 없다"), DAY)
    other = Query(S.replace("검사", "판사"), DAY)
    checks = [dict(state="UNKNOWN") for _ in range(4)]
    assert reach(
        [q, same, other, Query(S, DAY, context="추가")], checks, {key}, set()
    ) == {"outside_sample": 2, "no_match": 1, "scope": 1}
    assert reach([q], checks[:1], {key}, {key}) == {"in_sample": 1}
    assert all(c == {"state": "UNKNOWN"} for c in checks)


def test_real_reader_interface_without_weights(monkeypatch, tmp_path):
    import sys
    from types import SimpleNamespace
    from law_rag.reasoning import propose316_local as local

    log = []

    class Fake:
        def __init__(self):
            self._ctx = SimpleNamespace(
                ctx=1, kv_cache_clear=lambda: log.append("clear")
            )

        def tokenize(self, text, add_bos, special):
            return list(text)

        def reset(self):
            log.append("reset")

        def eval(self, ids):
            log.append(bytes(ids))

        def n_ctx(self):
            return 3072

    raw = [0.0] * 256
    raw[ord("2")] = 1.0
    monkeypatch.setitem(
        sys.modules,
        "llama_cpp",
        SimpleNamespace(llama_get_logits_ith=lambda *args: raw),
    )
    monkeypatch.setattr(
        local, "LocalModel", lambda *a, **kw: SimpleNamespace(model=Fake())
    )
    reader = Reader(tmp_path, "2b", 4)
    titles = ["첫째", "둘째", "셋째"]
    for text in (S, "다른 원문"):
        item = reader.infer(text, titles)
        assert decode(text, titles, item) == (2, 2, 2)
        assert log[-5:] == [
            "reset",
            "clear",
            prompt(text, titles).encode(),
            b"2,",
            b"2,",
        ]
    with pytest.raises(ValueError):
        reader.infer("가" * 2000, titles)


def test_replay_refuses_unregistered_predictions(tmp_path, monkeypatch):
    from tools import score_propose316 as grader

    registered = tmp_path / "registered"
    registered.write_text('{"version":316}', encoding="utf-8")
    (tmp_path / "lock316").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(grader, "LOCK", registered)
    monkeypatch.setattr(
        grader, "key_marks", lambda *_: pytest.fail("premature grading")
    )
    with pytest.raises(ValueError, match="unregistered"):
        grader.score(tmp_path, tmp_path, tmp_path, tmp_path)
