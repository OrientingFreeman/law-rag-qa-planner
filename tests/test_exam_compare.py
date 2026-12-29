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
