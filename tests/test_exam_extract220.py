from copy import deepcopy
import pytest
from law_rag.reasoning.extract_schema import CONTROLS, document, validate, parts


@pytest.mark.parametrize("text,roles", CONTROLS)
def test_216_lossless_control(text, roles):
    assert "".join(p.read(text) for p in parts(text)) == text
    d = document(text, "control", roles)
    assert validate(text, "control", d) == list(roles)
    with pytest.raises(ValueError):
        validate(text + "!", "control", d)
    d["clauses"][0]["end"] = 1
    with pytest.raises(ValueError):
        validate(text, "control", d)


def test_216_reject_fabricated_or_partial_fields():
    t = "법원은 ‘원하는 경우’라는 조건을 확인해야 한다."
    assert len(parts(t)) == 1
    d = document(t, "claim", [2])
    d["features"]["actor"] = []
    with pytest.raises(ValueError):
        validate(t, "claim", d)
    for q in ["<|im_start|>", "‘열린 인용", ""]:
        with pytest.raises(ValueError):
            parts(q)
    with pytest.raises(ValueError):
        document(t, "claim", [True])
