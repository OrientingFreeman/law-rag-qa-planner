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


def unit(key, text, day="2020-01-01", kind="statute"):
    from law_rag.reasoning.rebuttal_search import Passage

    return Passage(key, text, "edition", "article", day, kind, "checked")


def test_three_independent_channels_also_keep_below_cutoff_and_review():
    from law_rag.reasoning.rebuttal_search import CounterSearch

    p = "검사는 기록을 송부할 수 있다."
    n = "검사는 기록을 송부할 수 없다."
    xs = [
        unit("yes", p),
        unit("no", n),
        unit("copy", p, kind="review"),
        unit("ex", p + " 다만 신청이 있는 경우에는 " + n),
    ]
    idx = CounterSearch(xs, "2020-01-01")
    hits = idx.search(p, 1)
    assert hits["opposition"] == ["no"]
    assert hits["exceptions"] == ["ex"]
    assert {"yes", "no", "copy"} <= set(hits["exact"])
    assert not idx.units["copy"].eligible
    assert hits == CounterSearch(reversed(xs), "2020-01-01").search(p, 1)
    with pytest.raises(ValueError):
        CounterSearch(xs, "2019-12-31")
    with pytest.raises(ValueError):
        CounterSearch(xs + xs, "2020-01-01")


def test_latest_provision_and_change_warnings_are_as_of_exam_date():
    from law_rag.reasoning.rebuttal_search import dated

    laws = {
        y: dict(
            id=y,
            law="001671",
            day=y + "-01-01",
            rows={"cpa.1.0": dict(text=y, caution=False, items=False)},
        )
        for y in ("2018", "2019", "2021")
    }
    cases = {
        "p1.1": dict(day="2018-01-01", ref="old", certificate=None, body="holding", source="p1")
    }
    xs = list(dated(cases, {"old": "2020-01-01"}, laws, "2019-05-01"))
    assert xs[0].text == "2019" and xs[0].eligible and not xs[1].eligible
    assert len(list(dated(cases, {"old": "2020-01-01"}, laws, "2020-01-01"))) == 1
    cases["p1.1"]["certificate"] = dict(kind="partial")
    with pytest.raises(ValueError):
        list(dated(cases, {}, laws, "2020-01-01"))


def test_reversal_preserves_qualifiers():
    from law_rag.reasoning.rebuttal_search import terminal

    root, end, rev = terminal("검사는 신청이 있는 경우에는 기록을 제출할 수 없다.")
    assert root == "검사는신청이있는경우에는기록을제출" and rev == "할수있다"
    assert terminal("증거능력이 인정되지 않는다.")[2] == "증거능력이인정된다"
