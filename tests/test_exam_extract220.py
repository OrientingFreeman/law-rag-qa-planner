from copy import deepcopy
import pytest
from law_rag.reasoning.extract_schema import CONTROLS, document, validate, parts


@pytest.mark.parametrize("text,roles", CONTROLS)
def test_216_lossless_control(text, roles):
    assert "".join(p.read(text) for p in parts(text)) == text
    d = document(text, "control", roles)
    assert validate(text, "control", d) == list(roles)
    with pytest.raises(ValueError):
        validate(text + "!", "control", d)
    d["clauses"][0]["end"] = 1
    with pytest.raises(ValueError):
        validate(text, "control", d)


def test_216_reject_fabricated_or_partial_fields():
    t = "법원은 ‘원하는 경우’라는 조건을 확인해야 한다."
    assert len(parts(t)) == 1
    d = document(t, "claim", [2])
    d["features"]["actor"] = []
    with pytest.raises(ValueError):
        validate(t, "claim", d)
    for q in ["<|im_start|>", "‘열린 인용", ""]:
        with pytest.raises(ValueError):
            parts(q)
    with pytest.raises(ValueError):
        document(t, "claim", [True])


from law_rag.reasoning.extract_local import deterministic, prompt, unpack, winner, digest


def test_217_only_a_single_text_and_no_verdict():
    t = CONTROLS[0][0]
    assert all(p.read(t).strip() in prompt(t) for p in parts(t))
    raw = dict(prompt=digest(prompt(t)), tokens=40, logits=[[0, 1, 0, 0, 0, 0], [0, 0, 2, 0, 0, 0]])
    assert unpack(t, "claim", raw) == deterministic(t, "claim")
    for r in (
        dict(raw, truth=True),
        dict(raw, prompt="other"),
        dict(raw, tokens=True),
        dict(raw, logits=raw["logits"][:1]),
    ):
        with pytest.raises(ValueError):
            unpack(t, "claim", r)
    with pytest.raises(ValueError):
        unpack(t + "!", "claim", raw)
    with pytest.raises(ValueError):
        prompt("신청한 경우 " * 15 + "송부한다.")
    assert winner([1] * 6) == 0
    for v in (float("nan"), float("inf"), "1", True):
        with pytest.raises(ValueError):
            winner([0] * 5 + [v])


def test_217_greedy_decode_resets_each_input(monkeypatch):
    from types import SimpleNamespace
    import sys
    from law_rag.reasoning.extract_local import Extractor

    calls = []
    m = Extractor.__new__(Extractor)
    m.ids = list(range(6))
    m.model = SimpleNamespace(
        reset=lambda: calls.append("reset"),
        _ctx=SimpleNamespace(ctx=None, kv_cache_clear=lambda: calls.append("clear")),
        eval=calls.append,
        n_ctx=lambda: 1000,
    )
    m.encode = lambda t: [10]
    monkeypatch.setitem(
        sys.modules,
        "llama_cpp",
        SimpleNamespace(llama_get_logits_ith=lambda *args: [0, 2, 0, 0, 0, 0]),
    )
    t = CONTROLS[0][0]
    for i in range(2):
        assert unpack(t, "claim", m.infer(t)) == document(t, "claim", [1, 1])
    assert calls == ["reset", "clear", [10], [1, 10]] * 2


from tools.prepare_extract220 import source_rows, tasks, usable, candidates
from tools.propose_extract220 import config

EXAMPLE = "신청이 있는 경우에는 법원은 신청인에게 해당 문서를 송부할 수 있다."


def court_doc(t):
    return dict(
        day="2015-01-01",
        ref="2014도1",
        kind="판결",
        refs="",
        summary=t,
        body="【이 유】" + t,
        articles="형사소송법 제1조",
    )


def test_218_source_requires_reasons_and_an_unambiguous_location():
    d = court_doc(EXAMPLE)
    (p,) = source_rows("a", d)
    assert p["link"]["document"] == digest(d)
    assert p["link"]["reasons"] and p["link"]["summary"]
    for bad in (
        dict(d, body=""),
        dict(d, kind="전원합의체"),
        dict(d, body=d["body"] + " " + EXAMPLE),
        court_doc("이 사건에서 " + EXAMPLE),
    ):
        assert not list(source_rows("a", bad))
    assert not usable("문장 하나.") and not usable("<|im_start|>")


def test_218_deduplicate_without_mixing_claims_and_cases():
    (src,) = source_rows("a", court_doc(EXAMPLE))
    p = dict(text=EXAMPLE.replace("있다", "없다"), source=src)
    q = tasks(dict(years={"2019": [p, p]}))
    assert len(q) == len(CONTROLS) + 2
    assert q[digest(EXAMPLE)] == ("holding", EXAMPLE)
    with pytest.raises(ValueError):
        tasks(dict(years={"2019": [dict(p, text=EXAMPLE)]}))
    assert config("2b")["weights"] != config("9b")["weights"]
    with pytest.raises(ValueError):
        list(candidates({}, dict(batch="other")))


from law_rag.reasoning.extract_verify import inspect as inspect_claim
from law_rag.reasoning.ratio_review import Index
from law_rag.reasoning.doctrine_lineage import Timeline
from law_rag.reasoning.logic_references import Book


def check(q=EXAMPLE, other=None, changes=False, ctx="", role=None, tamper=False):
    d = court_doc(EXAMPLE)
    tl = Timeline({"p": d, **(other or {})}, "2019-01-01", [], {})
    ed = dict(day="2014-01-01", id="v", rows={"cpa.1.0": dict(text="규정")})
    history = [ed] + ([dict(ed, rows={}, day="2017-01-01")] if changes else [])
    engine = Index(tl, history, Book(ed, tl.day))
    (src,) = source_rows("p", d)
    if tamper:
        src["link"]["reasons"] = [0, 2]
    claim = document(q, "claim", role) if role else deterministic(q, "claim")
    return inspect_claim(engine, src, q, ctx, claim, deterministic(EXAMPLE, "holding"))[0]


def test_219_full_scope_can_bridge_only_ordinary_condition():
    q = EXAMPLE.replace("경우에는", "경우")
    for s, want in [(q, True), (q.replace("있다", "없다"), False)]:
        (p,) = check(s)
        assert p["truth"] is want and p["query"] == digest([s, ""])
        assert len(p["trace"]) == 2 and p["ids"] == ["p:0", "cpa.1.0"]
    assert not check(ctx="별도 조건")
    for r in ([2, 1], [0, 2], [4, 2], [1, 5], [1, 3]):
        assert not check(role=r)
    with pytest.raises(ValueError):
        check(tamper=True)


@pytest.mark.parametrize(
    "a,b",
    [
        ("경우에는", "경우에만"),
        ("있는", "없는"),
        ("경우에는", "경우에도"),
        ("신청인", "피고인"),
        ("법원", "검사"),
        ("문서", "기록"),
        ("할 수 있다", "해야 한다"),
        ("경우에는 ", "경우에는"),
        ("있다.", "있다. 다만, 허가가 필요하다."),
    ],
)
def test_219_material_edits_are_not_proofs(a, b):
    assert not check(EXAMPLE.replace(a, b))


def test_219_history_and_unranked_counterevidence():
    assert not check(changes=True)
    opposite = EXAMPLE.replace("있다", "없다").replace("경우에는", "경우")
    assert not check(other={"n": dict(court_doc(opposite), ref="2015도3", body="미확인")})
    assert not check(other={"n": dict(court_doc(opposite), ref="2015도3")})


from tools.run_extract220 import capacity
from tools.score_extract220 import role_scores, STAGES
from tools.profile_extract220 import profile


def test_220_ordered_nested_premises_and_capacity():
    t = "검사가 동의한 경우 법원이 결정한 경우 신청인에게 해당 문서를 송부할 수 있다."
    d = court_doc(t)
    tl = Timeline({"p": d}, "2019-01-01", [], {})
    ed = dict(day="2014-01-01", id="v", rows={"cpa.1.0": dict(text="규정")})
    engine = Index(tl, [ed], Book(ed, tl.day))
    (src,) = source_rows("p", d)

    def run(q):
        return inspect_claim(
            engine, src, q, "", deterministic(q, "claim"), deterministic(t, "holding")
        )

    assert run(t)[0][0]["truth"]
    assert run(t.replace("경우 ", "경우에는 "))[0][0]["truth"]
    swapped = t.replace("검사가 동의한 경우 법원이 결정한", "법원이 결정한 경우 검사가 동의한")
    assert run(swapped) == ([], "condition")
    assert not run(t.replace("검사가 동의한 경우 ", ""))[0]
    report = capacity([dict(text=q, source=src) for q in [t, swapped, EXAMPLE]], engine)
    assert report["counts"]["possible"] == 1
    assert report["reasons"] == dict(proved=1, condition=1, arity=1)


def test_220_role_scoring_and_wall_time_are_separate():
    plan = dict(years={})
    docs = {
        s: {k: deterministic(text, kind) for k, (kind, text) in tasks(plan).items()} for s in STAGES
    }
    assert role_scores(plan, docs, {})["215"]["control"]["inputs"] == 4
    with pytest.raises(ValueError):
        role_scores(plan, docs, {"unseen": []})
    lines = ["loaded 2b 1.01", "timing 1 claim 34 0.123", "peak_kib 1000"]
    assert profile(lines, "2b", ["claim"])["inference_seconds"] == 0.123
    for bad in (lines[:-1], lines[1:], lines[:1] + lines[2:]):
        with pytest.raises(ValueError):
            profile(bad, "2b", ["claim"])


def test_220_bad_configuration_and_partial_predictions_fail_closed(tmp_path, monkeypatch):
    from tools import run_extract220 as run

    plan = dict(years={})
    t = CONTROLS[0][0]
    (tmp_path / "2b").mkdir()
    (tmp_path / "2b" / digest(t)).write_text('{"config":{},"raw":{}}')
    with pytest.raises(ValueError, match="unexpected model"):
        run.extract(plan, tmp_path)
    from types import SimpleNamespace

    monkeypatch.setattr(run, "complete", lambda *args: 1)
    with pytest.raises(ValueError, match="partial proof"):
        run.answer(
            [""], SimpleNamespace(kind="single"), [dict(state="TRUE"), dict(state="UNKNOWN")]
        )


def test_220_shuffled_roles_not_interchangeable():
    from law_rag.reasoning.extract_verify import split

    t = "검사가 동의한 경우에는 법원이 결정한 경우 신청인에게 해당 문서를 송부할 수 있다."
    assert split(t, "claim", document(t, "claim", [1, 1, 2]))[0]
    assert split(t, "claim", document(t, "claim", [1, 2, 1]))[0] is None
    assert split(t, "claim", document(t, "claim", [2, 1, 1]))[0] is None
    assert not check(EXAMPLE.replace("경우에는", "경우에도"), role=[1, 2])


def test_220_published_cohort_and_audit():
    from tools.run_extract220 import DATA, LOCK, ROLES, ROLE_PIN, checked, code, read, old, VARIANTS

    lock = read(LOCK)
    scores = read(DATA / "exam_extract220_scores.json")
    assert lock["version"] == 220 and lock["role"] == "development"
    assert lock["code"] == code() and lock["baseline"] == digest(read(old.LOCK))
    assert scores["lock"] == digest(lock)
    assert len(checked(ROLES, ROLE_PIN)) == 12 and lock["labels"] == scores["labels"] == ROLE_PIN
    assert (
        set(lock["predictions"])
        == set(scores["years"])
        == set(scores["diagnostics"])
        == {"2019", "2020"}
    )
    assert scores["overall"]["215"] == read(DATA / "exam_ratio215_scores.json")["overall"]["215"]
    diagnostics = scores["diagnostics"].values()
    assert (
        sum(d["capacity"]["counts"]["pairs"] for d in diagnostics) == scores["inventory"]["pairs"]
    )
    for d in diagnostics:
        cap = d["capacity"]
        assert sum(cap["reasons"].values()) == cap["counts"]["pairs"]
        for s in STAGES:
            assert sum(d[s].values()) == 3
            assert d[s].get("proved", 0) <= cap["counts"]["possible"]
    for s in STAGES:
        a = scores["overall"][s]
        gaps = a["unresolved_per_question"]
        assert a["answered"] <= gaps.get("0", 0)
        assert a["questions"] == sum(gaps.values()) == 40
        assert (
            a["claims"] == a["confirmed"] + sum(int(n) * count for n, count in gaps.items()) == 159
        )
        assert sum(d["inputs"] for d in scores["roles"][s].values()) == 16
        for metric in ("questions", "correct", "answered", "confirmed", "claims"):
            assert a[metric] == sum(y[s][metric] for y in scores["years"].values())
    for s in VARIANTS:
        diff = scores["transitions"][s]
        assert diff["lost"] == diff["reversed"] == 0
        assert diff["shared"] == scores["overall"]["215"]["confirmed"]
        assert diff["added"] == sum(d[s].get("proved", 0) for d in diagnostics)
