import pytest
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.logic_audit import diagnose


def test_205_tracks_raw_positions_even_on_review():
    q = "전항의 경우에는 신청 또는 청구를 할 수 있다."
    d = dict(text=digest(q), held=True, reason="review", axes=[], nearest=None, claim="x")
    a = diagnose(q, "", d)
    assert a["status"] == "grammar" and a["held"] and a["needs"] == "independent_review"
    assert [q[i:j] for i, j, k in a["markers"]] == ["전항", "경우", "또는"]
    with pytest.raises(ValueError):
        diagnose(q + "!!", "", d)
