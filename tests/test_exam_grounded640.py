from dataclasses import replace
import pytest
from law_rag.reasoning import grounded640 as g


def test_bound_text():
    t = "조건이면 효과"
    r = g.Reading(g.digest(t), (g.Part(0, 2, True),), (g.Part(5, 7, False),))
    assert r.verify(t).complete
    assert not replace(r, guards=()).complete
    assert not replace(r, effects=(g.Part(5, 7, None),)).complete
    with pytest.raises(ValueError):
        r.verify(t + " ")
    for x in [
        g.Part(-1, 1, True),
        g.Part(1, 20, True),
        g.Part(4, 5, True),
        g.Part(0, 2, 1),
    ]:
        with pytest.raises(ValueError):
            x.quote(t)
