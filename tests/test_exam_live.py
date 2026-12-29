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
