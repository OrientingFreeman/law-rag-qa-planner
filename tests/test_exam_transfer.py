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


from types import SimpleNamespace
from law_rag.reasoning.exam_transfer import TransferIndex, literal, topic


def test_scope_and_modality():
    text = "법원은 신청에 따라 증거를 조사할 수 있다."
    u = SimpleNamespace(key="a", case=False, items=False, status="new", text=text)
    assert literal(text, [u])["truth"] is True
    assert literal(text.replace("있다", "없다"), [u])["truth"] is False
    assert literal(text.replace("법원", "검찰"), [u]) is None
    assert literal("다만 " + text, [u]) is None
    assert (
        literal(
            text,
            [u, SimpleNamespace(**{**vars(u), "key": "b", "text": text.replace("있다", "없다")})],
        )
        is None
    )


def test_blind_retrieval():
    def statute(day, text):
        return dict(day=day, id=day, rows={"cpa.1.0": dict(title="대상", text=text, items=False)})

    docs = {
        "a": statute("2024-01-01", "법원은 신청에 따라 증거를 조사할 수 있다."),
        "b": statute("2024-07-01", "미래 개정"),
    }
    idx = TransferIndex(docs, "2024-06-30")
    a, b = [
        idx.request(f"증거에 대한 설명으로 가장 {p} 것은?", "법원의 증거조사")[0]
        for p in ["옳은", "옳지 않은"]
    ]
    assert a == b and a["context"] == "증거"
    assert [u["day"] for u in a["evidence"]] == ["2024-01-01"]
    assert topic("다음 중 사유가 아닌 것은?") == "사유"
