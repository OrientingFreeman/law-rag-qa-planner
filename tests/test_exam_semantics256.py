from dataclasses import replace
import pytest
from law_rag.reasoning.semantics256_frame import frame


def test_source_binding():
    text = "형사소송법 제1조에 따라 신청한 경우에는 법원은 3일 이내에 서류를 교부하여야 한다."
    f = frame(text)
    assert f.verify(text) and f.modality == "duty" and f.polarity is True
    for name in (
        "subject",
        "condition",
        "temporal",
        "authority",
        "effect",
        "action",
        "object",
        "modality",
    ):
        assert f.fields[name] and all(s.read(text) for s in f.fields[name])
    with pytest.raises(ValueError):
        replace(f, polarity=False).verify(text)
    with pytest.raises(ValueError):
        f.verify(text.replace("3일", "2일"))


def test_quote_is_not_conclusion():
    f = frame("법원은 ‘허가할 수 있다’는 말을 인용하였다.")
    assert f.polarity is None
    assert not f.fields["authority"]
    with pytest.raises(ValueError):
        frame("‘열람할 수 있다.")
