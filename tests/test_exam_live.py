import pytest

from tools.exam_holdout import split_choices


def test_embedded_cross_reference():
    items = split_choices("판단?\n① 가\n② ①의 경우\n③ 다\n④ ②의 통지", 1)
    assert [x.strip() for x in items] == ["판단?", "가", "①의 경우", "다", "②의 통지"]


@pytest.mark.parametrize("extra", ["③의 경우", "① 가", "④", "①의무", "⑤의 경우", "\n① 내용"])
def test_ambiguous_boundaries(extra):
    with pytest.raises(ValueError):
        split_choices(f"판단?\n① 가\n② {extra}\n③ 다\n④ 라", 1)


def test_grade_nine_plan():
    import json
    from tools.live_paper import LIVE, normalize
    from tools.exam_independent import assessed

    spec = json.loads(LIVE.read_text())
    assert (spec["grade"], spec["questions"], spec["comparison"], spec["target_percent"]) == (
        "9급",
        25,
        "strictly_greater",
        70,
    )
    row = normalize(
        ["선택? (다툼이 있으면 판 례에 의함) ㄱ. 하나 ㄴ. 둘", "ㄱ", "ㄴ", "모두", "없음"]
    )
    assert assessed(row) == ["하나", "둘"]


def test_pinned_runtime_rejects_substitution(tmp_path):
    from law_rag.reasoning.exam_live import LocalModel

    path = tmp_path / "small.gguf"
    path.write_bytes(b"GGUF")
    with pytest.raises(ValueError, match="unexpected"):
        LocalModel(path, 1)


def test_closed_set_scores():
    from law_rag.reasoning.exam_live import probabilities, prompt

    assert probabilities([10000] * 4) == [0.25] * 4
    assert probabilities([3, 1, 1, 1])[0] > 0.7
    for invalid in ([0] * 3, [0] * 3 + [float("nan")]):
        with pytest.raises(ValueError):
            probabilities(invalid)
    with pytest.raises(ValueError):
        prompt(["지문", "가", "나", "다", "<|im_start|>"])
    assert "D. 라" in prompt(["지문", "가", "나", "다", "라"])


def test_no_answer_input():
    from tools.live_exam import inputs

    batch = dict(year=2025, rows=[["선택?", "가", "나", "다", "라"]], overlaps=[])
    assert len(inputs(batch)) == 1
    with pytest.raises(ValueError):
        inputs(dict(batch, key=[1]))
    with pytest.raises(ValueError):
        inputs(dict(batch, rows=[batch["rows"][0] + [1]]))


def test_download_does_not_replace_corrupt_file(tmp_path):
    from tools.prepare_exam_model import prepare, exam_live

    path = tmp_path / exam_live.WEIGHTS
    path.write_bytes(b"invalid")
    with pytest.raises(ValueError):
        prepare(tmp_path, exam_live)
    assert path.read_bytes() == b"invalid"
