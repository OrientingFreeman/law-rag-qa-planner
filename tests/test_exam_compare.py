import pytest
from law_rag.reasoning.exam_variants import MODELS, Local
from tools.compare_exam import experiment, plan

BATCH = dict(
    year=2025,
    overlaps=[],
    rows=[["질문?", "가", "나", "다", "라"], ["검색?", "마", "바", "사", "아"]],
)


class Corpus:
    cutoff = "2025-07-05"

    def search(self, row):
        return [dict(id="ref", day=self.cutoff)] if row[0] == "검색?" else []

    def render(self, row, hits):
        return "근거가 있는 문항"


class Backend:
    config = dict(provider="local", model="test")

    def __init__(self):
        self.calls = []

    def answer(self, text):
        self.calls.append(text)
        return dict(choice=len(self.calls), status="ok", input_tokens=10, output_tokens=0)


def test_matched_pairs_include_every_question_without_duplicate_inference():
    backend = Backend()
    trial = experiment(BATCH, Corpus(), backend)
    one, two = trial["records"]
    assert len(backend.calls) == 3 and one["direct"] == one["rag"]
    assert two["direct"]["choice"] == 2 and two["rag"]["choice"] == 3
    assert trial["plan"] == experiment(BATCH, Corpus(), Backend())["plan"]
    assert "질문" not in str(trial)
    assert all("2025" not in x for x in backend.calls)


def test_input_boundaries():
    with pytest.raises(ValueError):
        plan(dict(BATCH, year=2024), Corpus())
    with pytest.raises(ValueError):
        plan(dict(BATCH, key=[1, 2]), Corpus())


@pytest.mark.parametrize("name", MODELS)
def test_wrong_weight_cannot_be_compared(tmp_path, name):
    (tmp_path / MODELS[name].WEIGHTS).write_bytes(b"wrong")
    with pytest.raises(ValueError, match="unexpected"):
        Local(tmp_path, name, 1)


def test_bounded_generation_closes_and_counts_without_exporting_text():
    from types import SimpleNamespace
    from law_rag.reasoning.exam_deliberate import bounded, structured, SUFFIX
    from law_rag.reasoning.exam_live import prompt

    calls = []
    m = SimpleNamespace(
        n_ctx=lambda: 32,
        token_eos=lambda: 9,
        eval=calls.append,
        reset=lambda: calls.append("reset"),
        _ctx=SimpleNamespace(kv_cache_clear=lambda: calls.append("clear")),
    )
    for seq, expected in [([5, 6], (2, "limit")), ([5, 7], (1, "closed")), ([9], (0, "eos"))]:
        calls.clear()
        assert bounded(m, [1], 7, [7, 8], 2, iter(seq).__next__) == expected
        assert calls[:3] == ["reset", "clear", [1]]
        assert calls[-1] == [7, 8]
    with pytest.raises(ValueError):
        bounded(m, [1], 7, [7, 8], 30, lambda: 7)
    text = prompt(BATCH["rows"][0])
    assert structured(text).endswith(SUFFIX)
    assert structured(text).split("user\n")[-1] == text.split("user\n")[-1]


@pytest.mark.parametrize("provider", ["openai", "gemini"])
def test_hosted_boundaries_and_protocol(monkeypatch, provider):
    import io, json
    from law_rag.reasoning.exam_live import prompt
    from law_rag.reasoning.exam_remote import Hosted, ENV

    monkeypatch.delenv(ENV[provider], raising=False)
    with pytest.raises(ValueError, match="allow-remote"):
        Hosted(provider, "model")
    with pytest.raises(ValueError, match=ENV[provider]):
        Hosted(provider, "model", enabled=True)
    monkeypatch.setenv(ENV[provider], "never-persist")
    with pytest.raises(ValueError):
        Hosted(provider, "evil/../model", enabled=True)
    backend = Hosted(provider, "model", enabled=True, steps=True)

    def post(req, timeout):
        data = json.loads(req.data)
        assert timeout == 90 and "never-persist" not in req.full_url + str(data)
        assert "<|im_start|>" not in str(data) and "질문" in str(data)
        if provider == "openai":
            assert req.full_url == "https://api.openai.com/v1/responses"
            assert req.get_header("Authorization") == "Bearer never-persist"
            assert data["store"] is False and data["max_output_tokens"] == 512
            payload = dict(
                status="completed",
                output=[
                    dict(type="reasoning"),
                    dict(type="message", content=[dict(type="output_text", text=" C ")]),
                ],
                usage=dict(input_tokens=10, output_tokens=12),
            )
        else:
            assert (
                req.full_url
                == "https://generativelanguage.googleapis.com/v1beta/models/model:generateContent"
            )
            assert (
                req.get_header("X-goog-api-key") == "never-persist" and "systemInstruction" in data
            )
            payload = dict(
                candidates=[
                    dict(
                        finishReason="STOP",
                        content=dict(parts=[dict(thought=True, text="ignored"), dict(text="C")]),
                    )
                ],
                usageMetadata=dict(promptTokenCount=10, totalTokenCount=22),
            )
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr(backend, "_open", post)
    result = backend.answer(prompt(BATCH["rows"][0]))
    assert result == dict(choice=3, input_tokens=10, output_tokens=12, status="ok")
    assert "never-persist" not in str(backend.config)


def test_refusal_partial_response_and_rate_limit(monkeypatch):
    from urllib.error import HTTPError
    from law_rag.reasoning.exam_remote import Hosted, parse
    from law_rag.reasoning.exam_live import prompt

    for text in ("B or C", "", "정답 A", "AB", "(D)"):
        item = dict(type="message", content=[dict(type="output_text", text=text)])
        assert parse("openai", dict(status="completed", output=[item]))["choice"] is None
    assert parse("gemini", dict(candidates=[dict(finishReason="MAX_TOKENS")]))["choice"] is None
    assert parse("openai", dict(status="incomplete"))["choice"] is None
    monkeypatch.setenv("OPENAI_API_KEY", "private")
    backend = Hosted("openai", "test", enabled=True)

    def fail(*args, **kwargs):
        raise HTTPError("url", 429, "private", {}, None)

    monkeypatch.setattr(backend, "_open", fail)
    for status in ("http_429", "blocked"):
        res = backend.answer(prompt(BATCH["rows"][0]))
        assert res["status"] == status and res["choice"] is None and "private" not in str(res)


def remote_trial():
    backend = Backend()
    backend.config = dict(provider="openai", model="abc")
    return experiment(BATCH, Corpus(), backend)


def test_measurement_charges_shared_inputs_once_and_keeps_refusals():
    from law_rag.reasoning.exam_metrics import summary

    run = remote_trial()
    run["records"][1]["direct"].update(choice=None, status="incomplete")
    report = summary(run, [1, 3], {"openai/abc": [1.0, 4.0]})
    assert report["direct"]["percent"] == 50
    assert report["direct"]["answered"] == 1 and report["rag"]["answered"] == 2
    assert report["rag"]["percent"] == 100
    assert report["paired"] == dict(retrieved=1, fixed=1, lost=0)
    assert report["experiment_api_usd"] == pytest.approx(30 / 1e6)
    assert report["rag"]["api_usd"] == pytest.approx(20 / 1e6)
    assert summary(run, [1, 3], {})["direct"]["api_usd"] is None
    run["records"][1]["rag"]["output_tokens"] = None
    assert summary(run, [1, 3], {"openai/abc": [1.0, 4.0]})["experiment_api_usd"] is None
    with pytest.raises(ValueError):
        summary(run, [1, 3], {"openai/abc": [-5, 9]})


@pytest.mark.parametrize(
    "change", ["date", "reused", "evidence", "truncated", "order", "status", "time", "weights"]
)
def test_tampering_fails_before_sheet_read(change, tmp_path):
    from tools.score_comparison import score

    run = remote_trial()
    first, second = run["records"]
    if change == "date":
        run["date"] = "2026-01-01"
    if change == "reused":
        first["rag"]["choice"] = 2
    if change == "evidence":
        second["evidence"] = []
    if change == "truncated":
        run["records"].pop()
    if change == "order":
        run["records"].reverse()
    if change == "status":
        second["rag"]["choice"] = None
    if change == "time":
        second["rag"]["elapsed_ns"] = -1
    if change == "weights":
        run["config"] = dict(provider="local", model="9b", weights="bad")
    with pytest.raises(ValueError, match="cohort|mismatch|response|timing|weights"):
        score(BATCH, Corpus(), [run], tmp_path / "missing", {})


def test_cannot_pass_one_run_twice():
    from tools.score_comparison import validated

    run = remote_trial()
    assert validated(BATCH, Corpus(), [run])["batch"] == run["batch"]
    with pytest.raises(ValueError, match="duplicate"):
        validated(BATCH, Corpus(), [run, run])


def test_selector_respects_unpriced_and_infeasible_strategies():
    from law_rag.reasoning.exam_selection import select, Limits

    def row(model, hits, price, delay):
        x = dict(usd_per_question=price, p95_ms=delay, correct=hits, answered=25, questions=25)
        return dict(config={"model": model}, direct=x, rag=x)

    rows = [row("missing", 25, None, 10), row("slow", 19, 0.03, 300), row("cheap", 18, 0, 20)]
    assert select(rows, Limits())["index"] == 1
    assert select(rows, Limits(tolerance_points=4))["index"] == 2
    assert select(rows, Limits(max_usd=0.02))["index"] == 2
    assert select(rows, Limits(max_p95_ms=30))["index"] == 2
    assert select(rows, Limits(max_p95_ms=19)) is None
    assert select(rows, Limits(), lambda cfg: cfg["model"] == "cheap")["index"] == 2
    rows[1]["direct"]["answered"] = 20
    assert select(rows, Limits())["index"] == 2
    for bad in (float("nan"), -1, float("inf")):
        with pytest.raises(ValueError):
            Limits(max_usd=bad)


def test_leave_one_out_cannot_use_held_answer_to_choose():
    from law_rag.reasoning.exam_selection import evaluate_selection, Limits

    r = remote_trial()
    # Only the second record has different predictions. When it is held out
    # the first tied record forces direct. No benefit from knowing the second key.
    result = evaluate_selection([r], [1, 3], {"openai/abc": [1, 1]}, Limits())
    assert result["correct"] == 1 and result["questions"] == 2
    assert result["choices"] == {"0/direct": 1, "0/rag": 1}
    skipped = evaluate_selection([r], [1, 3], {}, Limits())
    assert skipped["answered"] == 0 and skipped["questions"] == 2


def test_auto_runs_only_selected_mode_and_never_implies_consent(monkeypatch):
    from tools.select_exam import available, apply_choice

    monkeypatch.setenv("GEMINI_API_KEY", "private")
    assert not available(dict(provider="gemini"), None, False)
    backend = Backend()
    choice = dict(config=backend.config, mode="rag")
    record = apply_choice(BATCH, choice, backend, Corpus())
    assert len(backend.calls) == 2 and backend.calls[1] == "근거가 있는 문항"
    assert all(a["review_required"] for a in record["answers"])
    with pytest.raises(ValueError):
        apply_choice(BATCH, choice, backend)
    with pytest.raises(ValueError):
        apply_choice(BATCH, dict(choice, config={}), backend, Corpus())


def test_score_lock_covers_latency_used_for_selection(tmp_path):
    from tools.score_comparison import score, validated

    trial = remote_trial()
    expected = validated(BATCH, Corpus(), [trial])
    trial["records"][1]["rag"]["elapsed_ns"] += 1
    with pytest.raises(ValueError, match="changed since lock"):
        score(BATCH, Corpus(), [trial], tmp_path / "missing", {}, expected)


def test_gemma_turn_adapter_keeps_same_question_and_rejects_control_tokens(tmp_path):
    from law_rag.reasoning.exam_variants import gemma_chat
    from law_rag.reasoning.exam_live import prompt

    text = prompt(BATCH["rows"][0])
    gemma = gemma_chat(text)
    assert gemma.startswith("<start_of_turn>user\n")
    assert gemma.endswith("<end_of_turn>\n<start_of_turn>model\n")
    assert "질문?" in gemma and "A. 가" in gemma and "<|im_start|>" not in gemma
    with pytest.raises(ValueError):
        gemma_chat(text.replace("질문?", "<bos>질문?"))
    with pytest.raises(ValueError, match="Qwen"):
        Local(tmp_path, "gemma3-4b", 1, think_tokens=1)
