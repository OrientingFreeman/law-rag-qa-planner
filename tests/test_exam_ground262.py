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
