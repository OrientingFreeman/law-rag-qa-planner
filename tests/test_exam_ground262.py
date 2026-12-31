import pytest
from law_rag.reasoning.ground262_cases import split, shared, compact


def test_quoted_and_nested():
    s = "처분을한때에는‘있는경우에는’이라는말이없는한기록을제출하여야한다"
    g, e = split(s)
    assert len(g) == 2 and "".join(g) + e == s and e == "기록을제출하여야한다"
    assert compact("조문(條文) 1,000원(예외)") == "조문1,000원(예외)"


def test_shared_excludes_ambiguous():
    doc = dict(ref="fixture", day="2000-01-01", summary="지원은 의무", reasons="지원은의무")
    p = r"지원은(?P<kind>의무|재량)"
    assert shared("c", doc, p)[0]["kind"] == "의무"
    for bad in ("지원은재량", "지원은의무지원은의무", ""):
        assert not shared("c", dict(doc, reasons=bad), p)


from law_rag.reasoning.ground262_statutes import parse
from law_rag.reasoning.exam_live import digest


def law(raw, **extra):
    return parse(
        "cpa.1.1", dict(text=raw, **extra), dict(id="cpa.1.1", day="2019-01-01", hash=digest(raw))
    )


def test_proviso_and_incorporation():
    p = law("법원은 자료를 열람할 수 있다. 단, 동의가 없으면 예외로 한다.")
    assert p.proviso and not list(p.rules())
    p = law("제12조의2 제3항을 준용한다.")
    assert p.references == ("cpa.12-2.3",) and p.incorporates and not list(p.rules())
    with pytest.raises(ValueError):
        parse("cpa.1.1", dict(text="문장"), dict(id="cpa.1.1", hash="mismatch"))


def test_item_guard_cannot_be_lost():
    s = "다음 각 호의 어느 하나에 해당하는 경우에 신청이 없는 때에는 법원은 기록을 송부하여야 한다. 1. 사건이 종결된 때 2. 기록이 도착한 때"
    p = law(s, items=True)
    a, b = p.rules()
    assert len(a.conditions) == len(b.conditions) == 2 and a.conditions[0] != b.conditions[0]
    assert a.authority[0]["item"] == 1
    assert not list(law(s.replace("2.", "3."), items=True).rules())
    assert not list(law(s.replace("어느 하나", "모두"), items=True).rules())
    assert not list(law(s, items=True, caution=True).rules())
