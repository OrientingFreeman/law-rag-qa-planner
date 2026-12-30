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
