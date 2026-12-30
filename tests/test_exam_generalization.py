import pytest
from law_rag.reasoning.exam_mutations import variants, probe, summarize


def test_mutations_do_not_label_actor_or_quantity_swaps_as_false():
    text = "검사는 신청이 있는 경우에는 3일 이내에 구속영장을 청구할 수 있다."
    cases = {v.kind: v for v in variants(text)}
    assert cases["actor"].text.startswith("변호인은")
    assert cases["order"].text.startswith("신청이 있는 경우에는 검사는")
    assert cases["quantity"].expectation == cases["procedure"].expectation == "review"
    assert cases["paraphrase"].expectation == "same"
    assert cases["negation"].expectation == "opposite"
    out = summarize(probe(text, True, lambda t: None))
    assert out["absolute"]["abstained"] == 1
    with pytest.raises(ValueError):
        probe(text, 1, lambda s: False)


from law_rag.reasoning.exam_modality import predicate, topical


@pytest.mark.parametrize(
    "a,b,expected",
    [
        ("하여야 한다", "할 수 있다", True),
        ("할 수 있다", "해야 한다", None),
        ("할 수 없다", "하는 것은 허용되지 아니한다", True),
        ("할 의무가 없다", "하면 안 된다", None),
        ("해야 한다", "하지 않아도 된다", False),
        ("하지 않으면 안 된다", "해야 한다", True),
        ("할 수 있다", "할 수 없다", False),
    ],
)
def test_modal_direction(a, b, expected):
    p = "검사는 자료를 제출"
    assert predicate(p + a).compare(predicate(p + b)) is expected


def test_preserve_scope_in_normalization():
    assert (
        predicate("법원은 허가할 수 없다.").compare(predicate("법원은 원칙적으로 허가할 수 없다."))
        is None
    )
    assert topical("검사가 통지해야 한다.") == topical("검사는 통지해야 한다.")
    assert topical("검사가 통지한 경우에는 허용된다.") != topical(
        "검사는 통지한 경우에는 허용된다."
    )
    assert predicate("법원은 허가할 수 있다.").reverse() == predicate("법원은 허가할 수 없다.").key
