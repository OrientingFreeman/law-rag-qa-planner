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
