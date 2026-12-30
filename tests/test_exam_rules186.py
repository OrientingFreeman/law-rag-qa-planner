import pytest

from law_rag.reasoning.rule_frame import frame
from law_rag.reasoning.rebuttal_search import Passage


def statute(text, key="cpa.1.1", issued="2020-01-01"):
    return Passage(key, text, "edition", "1", issued, "statute", "checked")


def test_slots_keep_qualifiers_and_missing_polarity():
    u = statute("허가가 없는 경우에는 검사는 3일 이내에 서류를 제출할 수 없다. 다만, 예외가 있다.")
    f = frame(u.text, u)
    assert f.subject == ("검사",) and "서류" in f.object and "제출" in f.action
    assert f.time and f.authority and f.requirement[0][1] and f.exception
    assert f.polarity is False and f.modality == "금지" and f.effect.startswith("검사")
    assert frame("판결문").polarity is None
    assert f.fingerprint() != frame(u.text).fingerprint()
    with pytest.raises(ValueError):
        frame(u.text[:-1], u)
