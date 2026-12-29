import pytest

from tools.transfer_exam import extract, units, check


def test_separate_reprint():
    rows = extract(
        "1. 판단? (다툼이 있는 경우 판례에 의함)\n① A ② B ③ C ④ D\n정답: 비공개\n해설 ①\n2. 다음? ㄱ. 가 ㄴ. 나\n① ㄱ ② ㄴ ③ ㄱ, ㄴ ④ 없음\n정답 비공개",
        2,
    )
    assert rows[0] == ["판단?", "A", "B", "C", "D"]
    assert units(rows[0]) == rows[0][1:]
    assert units(rows[1]) == ["가", "나"]
    with pytest.raises(ValueError):
        check(dict(rows=rows))


@pytest.mark.parametrize(
    "bad", ["① A ② ④ D", "① A ② B ② C ④ D", "① A ② B ③ C ④ D 해설", "① A ② B ③ C ④ "]
)
def test_fail_closed(bad):
    with pytest.raises(ValueError):
        extract("1. 질문? " + bad + "\n정답", 1)
    with pytest.raises(ValueError):
        units(["질문? ㄱ. 가 ㄷ. 다", "a", "b", "c", "d"])
