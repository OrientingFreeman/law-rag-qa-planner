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
