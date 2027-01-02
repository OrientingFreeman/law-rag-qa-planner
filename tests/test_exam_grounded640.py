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


def test_law_candidates_are_bound_to_each_sentence():
    t = "신청이 있는 경우에는 할 수 있다. 의견이 있는 경우에는 할 수 없다(선행 판결 참조)."
    rows = list(g.extract_law(t))
    assert len(rows) == 2
    assert [x.effects[0].sign for x in rows] == [True, False]
    assert all(x.verify(t) for x in rows)
    assert "참조" not in rows[-1].effects[0].quote(t)
    assert not list(g.extract_law("단순한 사정의 나열이다."))
