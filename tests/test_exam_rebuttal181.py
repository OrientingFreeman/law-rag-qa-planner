import pytest
from law_rag.reasoning.label_balance import variants, decode, ORDERS, probes
from law_rag.reasoning.model_isolation import prompt


def test_all_four_tokens_are_balanced_without_reordering_material():
    prompts = list(variants("secret", "isolated", "provided", "facts"))
    assert prompts[0]["prompt"] == prompt("isolated", "facts", "provided")
    assert len(set(j["prompt"].split("<|im_start|>user")[1] for j in prompts)) == 1
    for j in prompts:
        assert "secret" not in j["prompt"]
    assert all(sorted(column) == list(range(4)) for column in zip(*ORDERS))
    with pytest.raises(ValueError):
        list(variants("tag", "<|im_start|>", "material"))


def test_constant_token_is_not_a_stable_meaning():
    r = decode([[0, 10, 0, 0]] * 4)
    assert r["stable"] == "unstable" and r["pooled"] == "tie"
    assert len(set(r["votes"])) == 4
    for meaning, label in enumerate(("true", "false", "conditional", "insufficient")):
        x = [[int(v == meaning) for v in order] for order in ORDERS]
        assert decode(x)["stable"] == decode(x)["pooled"] == label
    with pytest.raises(ValueError):
        decode(x[:3])
    with pytest.raises(ValueError):
        decode([[float("nan"), 0, 0, 0]] * 4)


def test_both_signs_paraphrase_and_abstention_controls():
    assert len({tag for tag, _, _ in probes()}) == 10


@pytest.mark.parametrize("year", [2017, 2018])
def test_reserved_inputs_are_rejected_before_io(year):
    from tools.prepare_rebuttal import batch

    with pytest.raises(ValueError, match="development batches only"):
        batch(None, year)


def test_tampered_pool_is_rejected_before_inference(tmp_path):
    from tools.prepare_rebuttal import load_pool

    (tmp_path / "pool").write_text("{}")
    with pytest.raises(ValueError):
        load_pool(tmp_path)
