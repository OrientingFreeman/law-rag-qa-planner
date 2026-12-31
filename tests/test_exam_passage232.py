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


from law_rag.reasoning.passage_rank import Index, fuse
from tools.embed_passage232 import blocks


def case(text, day="2010-01-01", issue="증거능력", summary="", refs="형사소송법 제310조"):
    return dict(
        day=day,
        body="【이 유】" + text,
        issue=issue,
        summary=summary,
        articles=refs,
        kind="판결",
        ref="2009도1",
        refs="",
    )


def test_228_no_future_document_frequency_or_neighbor_influence():
    q = query("피고인의 자백에 대한 보강증거가 될 수 없다.")
    docs = {"a": case(q.text), "b": case("관련 없는 문서")}
    day = "2019-01-01"
    today = {"a": 0.8, "b": 0.1}
    first = Index(docs, [q]).rank(q, day, today)
    docs["future"] = case(q.text * 15, "2021-01-01")
    second = Index(docs, [q, query("신청할 수 있다.")]).rank(q, day, today)
    assert first == second and all(arm[0] == "a" for arm in first.values())
    assert list(blocks(docs, [day, "2022-01-01"])) == [["a", "b"], ["future"]]
    with pytest.raises(ValueError):
        Index(docs, [q]).rank(q, day, dict(today, future=1))
    assert fuse((["x", "x", "y"], 1), (["y"], 1))[0] == "y"
