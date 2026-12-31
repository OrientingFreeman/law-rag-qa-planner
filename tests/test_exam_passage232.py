import pytest
from law_rag.reasoning.passage_query import query, articles, digest


def test_227_single_query_bound_to_elements():
    s = "형사소송법 제266조의4에 따라 항소심에서 검사는 열람·등사를 신청할 수 없다."
    q = query(s)
    assert q.cited == ("266-4",) and not set(q.related) & set(q.cited)
    assert {"항소심", "검사"} <= set(q.elements)
    assert q.effect == "permission" and "열람등사" in q.topics
    assert q.identity == digest(s) and q.trace() != query(s.replace("없다", "있다")).trace()
    assert query(s) == q


def test_227_inferred_references_are_never_citations():
    q = query("자백은 보강증거가 될 수 없다.")
    assert not q.cited and "310" in q.related
    assert articles("제12조의3 및 제12조") == {"12-3", "12"}
    with pytest.raises(ValueError):
        query("‘열린 인용문")
