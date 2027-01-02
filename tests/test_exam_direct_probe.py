"""Offline checks for the direct-evidence diagnostic. Models and private inputs optional."""

import json
from types import SimpleNamespace
import pytest

from tools import direct_exam_probe as probe
from tools import score_direct_exam as score


def test_preregistered_population_and_abstracts():
    refs, plan = probe.selection()
    summaries = probe.abstracts()
    assert len(refs) == len(set(refs.values())) == 26
    assert len(summaries) == 17
    assert set(summaries) == {k for k, (_, _, s) in plan.items() if s == "direct"}
    assert all(a < b and a >= 0 for a, b, _ in plan.values())
    assert all(
        x not in text
        for text in summaries.values()
        for x in ("①", "②", "③", "④", "<|", "정답")
    )


def test_passage_checks_position_and_date():
    d = {"body": "A. B.", "day": "2011-05-12"}
    a = probe.passage(d, "x", "2011-05-12", (3, 5, "direct"))
    assert a.text == "B." and a.trace()["hash"] == probe.digest("B.")
    with pytest.raises(ValueError):
        probe.passage(d, "x", "2011-05-11", (3, 5, "direct"))
    for start, end in [(0, 1), (1, 5), (0, 6), (2, 5), (-2, 5), (5, 5)]:
        with pytest.raises(ValueError):
            probe.passage(d, "x", "2014-05-12", (start, end, "direct"))


def test_control_has_other_dated_passage_and_no_other_claim():
    def item(year, text, k, s):
        return (
            year,
            SimpleNamespace(text=text),
            SimpleNamespace(key=k, text=s),
            "direct",
        )

    k1, k2, k3, k4 = sorted(probe.abstracts())[:4]
    cases = {
        "one": item(2019, "query1", k1, "source1"),
        "two": item(2019, "query2", k3, "source2"),
        "three": item(2020, "query3", k2, "source3"),
        "four": item(2020, "query4", k4, "source4"),
    }
    prompts = probe.messages(SimpleNamespace(rank=lambda q: []), cases)["one"]
    assert "source2" in prompts["control"] and "source1" not in prompts["control"]
    assert "source1" in prompts["direct"] and prompts["plain"] == prompts["retrieved"]
    assert prompts["direct"].replace("A 참 B 거짓", "A 거짓 B 참") == prompts["swapped"]
    for text in prompts.values():
        assert "query1" in text
        assert all(f"query{n}" not in text for n in [2, 3, 4])


def test_decoding_and_hold_are_separate():
    assert score.decision("swapped", "true") is False
    assert score.decision("swapped", "false") is True
    assert score.decision("direct", "false") is False
    assert score.decision("direct", "conditional") is None
    assert score.decision("swapped", "insufficient") is None
    with pytest.raises(ValueError):
        score.decision("direct", "maybe")


def test_score_pairs_count_abstentions_and_reversals():
    gold = {0: True, 1: False, 2: False}
    before = {0: None, 1: False, 2: True}
    after = {0: True, 1: None, 2: False}
    assert score.paired(gold, before, after) == dict(
        gained=2, lost=1, changed=3, exact_p=1
    )
    assert score.paired(gold, after, after)["exact_p"] == 1
    assert score.counts(gold, before) == dict(
        correct=1,
        incorrect=1,
        abstained=1,
        positive=1,
        negative=1,
        true_correct=0,
        false_correct=1,
    )
    with pytest.raises(ValueError):
        score.paired(gold, before, {})
    with pytest.raises(ValueError):
        score.counts({0: None}, {0: False})


def test_changed_cache_cannot_supply_predictions(tmp_path):
    t = "unrelated"
    raw = {"prompt": probe.digest(t), "tokens": 2, "logits": [2, 1, 0, 0]}
    p = tmp_path / probe.cache_key(t)
    job = {"x": {"plain": t}}
    p.write_text(json.dumps(dict(raw=raw, digest="wrong")))
    with pytest.raises(ValueError):
        score.load_model(job, tmp_path)
    raw["prompt"] = probe.digest("other")
    p.write_text(json.dumps(dict(raw=raw, digest=probe.digest(raw))))
    with pytest.raises(ValueError):
        score.load_model(job, tmp_path)


def test_nli_wrong_premise_rejected(tmp_path):
    data = {"a": {}, "b": {}}
    for row in data.values():
        for arm in ("direct", "retrieved", "control"):
            row[arm] = dict(binding="detached", prediction=dict(label="neutral"))
    (tmp_path / "klue.json").write_text(
        json.dumps(dict(data=data, checksum=probe.digest(data)))
    )
    cases = {
        k: (2019, SimpleNamespace(text=k), SimpleNamespace(key=k, text=k), "direct")
        for k in data
    }
    with pytest.raises(ValueError, match="unbound NLI"):
        score.load_klue(SimpleNamespace(rank=lambda q: []), cases, tmp_path)


def test_registered_direct_results():
    data = json.loads((probe.DATA / "exam_direct_results.json").read_bytes())
    assert data["plan"] == probe.PLAN and data["abstracts"] == probe.ABSTRACTS
    assert data["weights"] == probe.WEIGHTS.SHA256
    assert data["revision"] == score.REVISION
    assert data["runtime"] == probe.RUNTIME
    g = data["groups"]
    assert (g["all"]["n"], g["core"]["n"], g["limited"]["n"]) == (26, 17, 9)
    assert g["core"]["diagnostics"]["identity"] == 17
    assert g["core"]["diagnostics"]["retrieved"] == 17
    assert g["core"]["diagnostics"]["overlap"] == 4
    assert g["core"]["scores"]["reader_supplied"]["abstained"] == g["core"]["labelled"]
    assert g["core"]["scores"]["reader_abstract"]["abstained"] == g["core"]["labelled"]
    for name, group in g.items():
        assert 0 <= group["true"] <= group["labelled"] <= group["n"]
        for arm, s in group["scores"].items():
            assert s["correct"] + s["incorrect"] + s["abstained"] == group["labelled"]
            assert s["true_correct"] + s["false_correct"] == s["correct"]
            assert s["positive"] + s["negative"] == s["correct"] + s["incorrect"]
        for arm, d in group["versus_direct"].items():
            assert (
                group["scores"]["direct"]["correct"] - group["scores"][arm]["correct"]
                == d["gained"] - d["lost"]
            )
        for arm, d in group["nli_comparison"].items():
            assert (
                group["scores"]["nli_direct"]["correct"]
                - group["scores"]["nli_" + arm]["correct"]
                == d["gained"] - d["lost"]
            )
        assert ("abstract" in group["scores"]) == name.startswith("core")
        assert (
            group["scores"]["consistent"]["correct"]
            <= group["scores"]["direct"]["correct"]
        )
        for c in (*group["classes"].values(), *group["nli_classes"].values()):
            assert sum(c.values()) == group["labelled"]
    for total, a, b in (("all", "core", "limited"), ("core", "core2019", "core2020")):
        for key in ("n", "labelled", "true"):
            assert g[total][key] == g[a][key] + g[b][key]
        for arm, s in g[total]["scores"].items():
            for k, v in s.items():
                assert v == g[a]["scores"][arm][k] + g[b]["scores"][arm][k]


def test_controlled_answer_mapping_on_frozen_core():
    g = json.loads((probe.DATA / "exam_direct_results.json").read_bytes())["groups"][
        "core"
    ]
    assert g["labelled"] == 17 and g["true"] == 10
    assert g["classes"]["direct"] == dict(false=16, true=1)
    assert g["classes"]["swapped"] == dict(false=17)
    assert g["scores"]["swapped"]["positive"] == 17
    assert g["versus_direct"]["swapped"]["changed"] == 16
    assert g["scores"]["direct"]["correct"] == 8
    assert g["nli_classes"]["direct"] == dict(entailment=3, contradiction=2, neutral=12)
    assert g["scores"]["nli_direct"]["correct"] == 3
