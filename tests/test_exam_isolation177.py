import pytest
from law_rag.reasoning.transfer_audit import filtered, overlap, support, anchors, contrast, controls


def test_removing_the_only_support_reopens_the_proposition():
    c = dict(state="TRUE", proofs=[dict(method="local", truth=True)])
    assert filtered(c, lambda p: False)["state"] == "UNKNOWN"
    assert filtered(c, lambda p: True)["state"] == "TRUE"
    assert filtered(dict(c, review=True), lambda p: True)["state"] == "UNKNOWN"
    assert filtered(dict(c, state="CONFLICT"), lambda p: True)["state"] == "UNKNOWN"
    with pytest.raises(ValueError):
        filtered(dict(c, state="FALSE"), lambda p: False)
    assert c["state"] == "TRUE"


def test_topic_evidence_and_near_duplicate_purge_also_removes_siblings():
    a = dict(group=1, topics={"t"}, anchors={"p"}, grams=set("abcdef"), methods={"x"})
    b = dict(group=2, topics={"q"}, anchors={"u"}, grams=set("rstuvw"), methods={"y"})
    assert not overlap(a, b)
    for match in [dict(topics={"t"}), dict(anchors={"p"}), dict(grams=set("abcdeZ"))]:
        c = dict(b, **match)
        assert overlap(c, a)
        assert next(support([a, b, c]))["size"] == 0
    assert next(support([a, b]))["methods"] == ["y"]


def test_same_docket_different_units_and_dates():
    u = dict(day="2020", source="p10", ref="docket", body="판결문")
    data = dict(asof="2020", sources={"x": u, "y": dict(u, source="p11", body="이유")})
    assert anchors(data, ["x"]) & anchors(data, ["y"]) == {"case:docket"}
    with pytest.raises(ValueError):
        anchors(dict(data, asof="2019"), ["x"])


def test_contrasts_are_separate_from_the_development_questions():
    r = contrast(controls())
    assert sum(c["total"] for c in r.values()) == 96
    for arm in ("actor", "missing_condition"):
        assert r[arm]["deferred"] == 24
    assert r["negation"]["correct"] >= 12


def test_ablation_rechecks_entire_proof_path_and_alternatives():
    from tools.run_transfer176 import keep

    p = dict(method="whole_provision", truth=True, ids=["a", "b"])
    log = dict(retrieved=dict(channels=dict(bm25=["a"]), ids=["a", "b"]))
    assert not keep("bm25_10", p, [], log)
    assert keep("expanded", p, [], log)
    assert keep("strict", p, [], log)
    assert not keep("strict_recurring", p, [], log)
    assert not keep("no_curated", dict(p, method="reviewed_reason"), [], log)
    assert not keep("no_specialized", dict(p, method="required_element"), [], log)
    assert keep("neither", p, [], log)


@pytest.mark.parametrize("y", [2017, 2018])
def test_transfer_reserves_both_trials_without_opening_inputs(y):
    from tools.run_transfer176 import reference

    with pytest.raises(ValueError):
        reference(None, None, y)


def test_located_controls_keep_dockets_disjoint_and_whole():
    from tools.run_transfer176 import source_controls

    p = dict(ref="case", kind="whole", day="2019", fragment="피고인은 서류를 제출할 수 있다")
    cert = dict(
        day="2020", verified={"x": [p, p], "y": [dict(p, ref="old", kind="partial")]}, warnings=[]
    )
    assert len(list(source_controls(cert, set()))) == 2
    assert not list(source_controls(cert, {"case"}))


@pytest.mark.parametrize("y", [2017, 2018])
def test_model_refuses_trials_before_opening_reference(y):
    from tools.collect_isolation import inputs

    with pytest.raises(ValueError, match="development batches only"):
        list(inputs(None, y))


def test_prompt_has_one_assertion_and_no_ticket_rank_or_siblings():
    from law_rag.reasoning.model_isolation import request, render

    job = request("private_ticket", "B", "명제 본문", "공통 사실", "판결 근거", ["doc_key"])
    for model in ("9b", "2b", "gemma3-4b"):
        text = render(job, model)
        assert text.count("명제 본문") == 1 and "공통 사실" in text and "판결 근거" in text
        assert "private_ticket" not in text and "doc_key" not in text
    for marker in ("<|im_end|>", "<start_of_turn>", "<bos>"):
        with pytest.raises(ValueError):
            request("tag", "A", marker)
    with pytest.raises(ValueError):
        request("tag", "B", "명제")
    with pytest.raises(ValueError):
        request("tag", "A", "명제", material="금지")


def test_bm25_does_not_use_proof_ranks_or_future_text():
    from law_rag.reasoning.model_isolation import ranked_source

    doc = dict(body="현재", day="2019")
    data = dict(asof="2020", sources={"p@2": doc, "a": dict(doc, body="가" * 421), "b": doc})
    log = dict(retrieved=dict(channels=dict(bm25=["p@2", "a", "b"])))
    assert ranked_source(data, log) == ("b", "현재")
    with pytest.raises(ValueError):
        ranked_source(dict(data, asof="2018"), log)


def test_evidence_span_and_cumulative_treatments():
    from law_rag.reasoning.evidence_panel import Panel, bind, treatments
    from law_rag.reasoning.exam_live import digest
    from dataclasses import replace

    body = "가나다라마바사아자차카타파하" * 2
    raw = "【이 유】" + body
    doc = dict(
        full=digest(raw), summary=digest(body), change=False, disputed=False, ref="x", day="2019"
    )
    u = dict(body=body, source="p1", day="2019", ref="x")
    p = Panel("p1.1", 0, 0, len(body), "premise", "effect", "facts", "limit")
    pin = bind(p, u, "2020", doc, raw, body)
    for other in (dict(doc, disputed=True), dict(doc, change=True), dict(doc, full="changed")):
        with pytest.raises(ValueError):
            bind(p, u, "2020", other, raw, body)
    with pytest.raises(ValueError):
        bind(replace(p, span=1), u, "2020", doc, raw, body)
    data = dict(claim="query", context="", sources={"p1.1": u})
    seq = list(treatments("id", data, p, pin))
    assert [j["arm"] for j in seq] == list("CDEF")
    for i, j in enumerate(seq):
        assert body in j["prompt"]
        for k, token in enumerate(("premise", "facts", "limit"), 1):
            assert (token in j["prompt"]) == (k <= i)


def test_no_sampling_and_no_binary_guess_for_ties():
    from law_rag.reasoning.model_isolation import interpret, digest

    raw = dict(prompt=digest("text"), tokens=2, logits=[1, 1, 0, 0])
    assert interpret(raw, "text") == "insufficient"
    assert interpret(dict(raw, logits=[0, 0, 2, 0]), "text") == "conditional"
    for broken in (
        dict(raw, prompt="unbound"),
        dict(raw, logits=[float("nan"), 0, 1, 0]),
        dict(raw, tokens=3072),
    ):
        with pytest.raises(ValueError):
            interpret(broken, "text")


def test_replay_without_weights_never_generates_missing_predictions(tmp_path, monkeypatch):
    from tools import collect_isolation as ci
    from law_rag.reasoning.model_isolation import request
    import json

    job = request("id", "A", "주장")
    with pytest.raises(ValueError, match="missing inference"):
        list(ci.run([job], tmp_path, "9b"))

    class Stub:
        def __init__(self, *a, **kw):
            pass

        def infer(self, text, bos=False):
            return dict(prompt=ci.digest(text), tokens=3, logits=[0, 1, 2, 3])

    monkeypatch.setattr(ci, "LocalModel", Stub)
    result = list(ci.run([job], tmp_path, "9b", tmp_path))
    assert result == list(ci.run([job], tmp_path, "9b"))
    with pytest.raises(ValueError):
        list(ci.run([job], tmp_path, "2b"))
    file = tmp_path / result[0]["pin"]
    ck = json.loads(file.read_text())
    ck["raw"]["logits"].reverse()
    file.write_text(json.dumps(ck))
    with pytest.raises(ValueError, match="bad checkpoint"):
        list(ci.run([job], tmp_path, "9b"))


def test_models_are_scored_apart_from_question_decisions():
    from tools.score_isolation177 import compare

    labels = {n: dict(expected=v, review=None) for n, v in enumerate((True, False, None))}
    rows = [
        dict(id=i, arm=arm, label=v, tokens=1, seconds=1)
        for arm, values in (
            ("A", ["true", "conditional", "true"]),
            ("B", ["false", "false", "insufficient"]),
        )
        for i, v in enumerate(values)
    ]
    r = compare(rows, "AB", labels)
    assert r["paired"]["A_B"] == dict(gained=1, lost=1, net=0, changed=2)
    a = r["arms"]["A"]
    assert (a["unlabelled"], a["correct_over_labelled"], a["accuracy"]) == (1, 50, 100)
    assert a["external"]["labelled"] == 0
    assert r["arms"]["B"]["predicted_false_on_true"] == 1
    for seq in (rows[:-1], rows + [rows[0]]):
        with pytest.raises(ValueError):
            compare(seq, "AB", labels)


def test_manifest_is_verified_before_grading_sources(monkeypatch):
    from tools import score_isolation177 as sc

    monkeypatch.setattr(sc, "replay", lambda *args: ({}, {}, {"version": 177}))
    monkeypatch.setattr(sc, "read", lambda path: {"version": 175})
    monkeypatch.setattr(sc, "grading_rows", lambda *args: pytest.fail("early access"))
    with pytest.raises(ValueError, match="unregistered run"):
        sc.grade(None, None, None, None)


def test_fresh_comparison_requires_located_whole_and_no_unresolved_context():
    from law_rag.reasoning.transfer_audit import new_reading, digest

    text = "검사는 기록을 검토할 수 있다."
    u = dict(body=text, ref="ref", day="2019")
    d = dict(claim=text, context="", asof="2020", sources={"a": u})
    segment = dict(
        kind="whole", unit="a", ref="ref", day="2019", fragment=text, source=digest(text)
    )
    cert = dict(verified={"a": [segment]}, warnings=[])
    assert new_reading(d, ["a"], cert)["verdict"] is True
    assert new_reading(dict(d, context="사안"), ["a"], cert)["verdict"] is None
    assert new_reading(d, ["a"], dict(cert, warnings=["ref"]))["verdict"] is None
    with pytest.raises(ValueError):
        new_reading(dict(d, asof="2018"), ["a"], cert)
    assert (
        new_reading(d, ["a"], dict(verified={"a": [dict(segment, kind="fragment")]}, warnings=[]))[
            "located"
        ]
        == 0
    )


def test_unreported_exception_is_not_assumed_false():
    from law_rag.reasoning.transfer_audit import guard_controls

    r = guard_controls()
    assert r["sources"] == r["parsed"] == 9
    assert r["cases"] == r["structured"] == r["from_text"] == 45
    assert r["overclaim"] == 0


def test_public_comparison_keeps_diagnostics_separate_and_aggregate():
    from tools.run_transfer176 import DATA, read, digest
    from tools.run_isolation177 import OPEN, PANEL, BINDINGS

    lock = read(DATA / "exam_isolation177_lock.json")
    s = read(DATA / "exam_isolation177_scores.json")
    assert digest(lock) == s["lock"]
    assert set(lock["references"]) == {"2019", "2020"}
    assert (lock["open_plan"], lock["panel_plan"], lock["bindings"]) == (OPEN, PANEL, BINDINGS)
    assert sum(m["count"] for m in lock["models"].values()) == 288
    full = s["transfer"]["scores"]["all"]["full"]
    assert (full["confirmed"], full["claims"], full["correct"], full["abstained"]) == (
        79,
        159,
        4,
        36,
    )
    assert s["transfer"]["scores"]["all"]["strict"]["confirmed"] == 9
    assert s["open"]["paired"]["A_B"]["net"] == 7
    assert s["open"]["arms"]["B"]["labelled"] == 76
    assert s["same_B_C"]["count"] == 7
    for name, panel in s["panel"].items():
        assert set(panel["arms"]) == set("ABCDEF")
        for arm in panel["arms"].values():
            assert arm["correct"] + arm["incorrect"] + arm["abstained"] == 8

    def check(value):
        if isinstance(value, dict):
            assert not (
                {
                    "raw",
                    "id",
                    "claim",
                    "records",
                    "body",
                    "prompt",
                    "logits",
                    "key",
                    "trace",
                    "citations",
                    "text",
                }
                & value.keys()
            )
            for v in value.values():
                check(v)
        elif isinstance(value, list):
            for v in value:
                check(v)

    check(s)
