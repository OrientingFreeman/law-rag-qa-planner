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


from law_rag.reasoning.exam_transfer_model import infer, parse, validate
from law_rag.reasoning.exam_evaluation import digest
import sys


def test_model_boundary():
    r = dict(
        as_of="2024-02-01",
        subject="형사소송법",
        context="쟁점",
        claim="주장",
        evidence=[dict(id="a")],
    )
    r["id"] = digest(r)
    line = r["id"][:8] + " C 1 본문 규정의 예외에 해당하여 효과가 반대이다"
    assert parse([r], [line])[r["id"]]["reference"] == "a"
    for lines in ([], [line, line], [line.replace(" 1 ", " 2 ")], [line + "!" * 550]):
        with pytest.raises(ValueError):
            parse([r], lines)
    with pytest.raises(ValueError):
        validate([dict(r, answer="no")])
    with pytest.raises(ValueError):
        validate([dict(r, claim="edited")])
    result = list(infer([r], [sys.executable, "-c", "print('bad')"]))
    assert parse([r], result)[r["id"]]["truth"] is None


from tools.freeze_transfer import project, resolve
from tools.score_transfer import answers, measure


def test_mask_projection():
    row = ["옳은 것만을 모두 고른 것은? ㄱ. A ㄴ. B ㄷ. C", "ㄱ, ㄴ", "ㄴ", "ㄱ, ㄷ", "ㄷ"]
    assert project(row, [True, True, None]) == 1
    assert project(row, [True, None, None]) is None
    assert project(row[:-1] + ["ㄴ, ㄱ"], [True, True, False]) is None
    single = ["옳지 않은 것은?", "A", "B", "C", "D"]
    assert project(single, [True, None, True, True]) == 2
    assert project(single, [False, None, False, True]) is None
    assert project(["무엇인가?"] + single[1:], [True, None, False, True]) is None
    assert resolve(
        "assisted", dict(prior=True, literal=None), dict(truth=False, reference=None)
    ) == (None, "conflict")


def test_fixed_denominators():
    good = dict(choice=1, origins=["memory"] * 4 + ["held"])
    held = dict(choice=None, origins=["conflict"] + ["held"] * 4)
    assert not measure([good], [1], [])["passed"]
    all_decided = dict(choice=1, origins=["memory"] * 5)
    assert not measure([all_decided] * 10, [1] * 7 + [2] * 3, [])["passed"]
    assert measure([all_decided] * 9 + [held], [1] * 10, [])["passed"]
    with pytest.raises(ValueError):
        answers("61 형사소송법 7급 2")
    assert len(answers("61 형사소송법 7급" + " 1" * 25)) == 25


from tools.transfer_ollama import generate
from io import BytesIO
import json


def test_local_generation():
    def send(req, timeout):
        assert req.full_url == "http://127.0.0.1:11434/api/generate"
        payload = json.loads(req.data)
        assert payload["model"] == "test" and json.loads(payload["prompt"]) == {"claim": "명제"}
        assert payload["options"]["temperature"] == 0 and not payload["stream"]
        return BytesIO(b'{"done":true,"response":"ok"}')

    payload = {"instructions": "test", "request": {"claim": "명제"}}
    assert generate("test", payload, send) == "ok"
    with pytest.raises(ValueError):
        generate("test", payload, lambda *a, **k: BytesIO(b'{"done":false}'))
