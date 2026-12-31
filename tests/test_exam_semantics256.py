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


from law_rag.reasoning.semantics256_normal import normalize


@pytest.mark.parametrize(
    "a,b",
    [
        ("법원은 서류를 교부하여야 한다.", "서류가 법원에 의하여 교부되어야 한다."),
        ("기록을 검사는 제출할 수 있다.", "검사는 기록을 제출하는 것이 허용된다."),
        ("피고인은 증거를 제출하지 않으면 안 된다.", "被告人은 증거를 제출할 의무가 있다."),
        ("검사가 이뤄진 판결을 검토한다.", "검사가 이루어진 判決을 검토한다."),
    ],
)
def test_alignment(a, b):
    x, y = normalize(a), normalize(b)
    assert x.value == y.value and x.verify(a) and y.verify(b)
    for m in x.edits:
        assert m.source.read(a)
    with pytest.raises(ValueError):
        replace(y, value="다른말").verify(b)


def test_preserve_exceptions_and_quoted_content():
    s = "‘열람할 의무가 있다’는 특별한 사정이 없는 한 검사에게 적용되지 않는다."
    assert "열람할의무가있다" in normalize(s).value
    assert "없는한" in normalize(s).value
    assert normalize("의무가 없다").value != normalize("할 수 없다").value


from law_rag.reasoning.semantics256_alignment import align, resolve


@pytest.mark.parametrize(
    "other,result",
    [
        ("법원은 7일 이내에 서류를 교부할 의무가 있다.", "entailment"),
        ("법원은 7일 이내에 서류를 교부할 의무가 없다.", "contradiction"),
        ("법원은 7일 이내에 서류를 교부할 수 있다.", "neutral"),
        ("검사는 7일 이내에 서류를 교부해야 한다.", "neutral"),
        ("법원은 8일 이내에 서류를 교부해야 한다.", "neutral"),
        ("법원은 7일 이내에 기록을 교부해야 한다.", "neutral"),
        ("법원은 특별한 사정이 없는 한 7일 이내에 서류를 교부해야 한다.", "conditional"),
        ("법원은 7일 이내에 서류만을 교부하여야 한다.", "neutral"),
    ],
)
def test_same_scope(other, result):
    assert align("법원은 7일 이내에 서류를 교부하여야 한다.", other).relation == result


def test_conflicting_authorities():
    assert resolve(["contradiction", "entailment", "entailment"]) == "conflict"
    assert resolve([]) == "neutral"
    with pytest.raises(ValueError):
        resolve(["True"])
