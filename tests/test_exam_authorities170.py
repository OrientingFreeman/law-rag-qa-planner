from types import SimpleNamespace
import pytest
from law_rag.reasoning.exam_all_claims import complete
from law_rag.reasoning.exam_composite import Split


def c(name, v):
    return dict(
        label=name,
        state={True: "TRUE", False: "FALSE", None: "UNKNOWN"}[v],
        proofs=[dict(ids=["ref"], hashes=["hash"], truth=v)] if v is not None else [],
    )


def test_even_a_unique_choice_requires_every_supported_position():
    layout = Split(
        "single",
        tuple("ABCD"),
        tuple("abcd"),
        tuple(tuple(i == j for j in range(4)) for i in range(4)),
    )
    values = [True, False, False, None]
    assert layout.feasible(values) == [1]
    checks = [c(k, v) for k, v in zip("ABCD", values)]
    assert complete(layout, checks) is None
    checks[-1] = c("D", False)
    assert complete(layout, checks) == 1
    assert complete(layout, checks, True) is None
    checks[-1]["proofs"] = []
    assert complete(layout, checks) is None
    with pytest.raises(ValueError):
        complete(layout, checks[::-1])


def test_count_not_inferred_from_ranges():
    layout = Split("count", tuple("ABC"), tuple("abc"), (0, 1, 2, 3))
    assert complete(layout, [c("A", True), c("B", False), c("C", False)]) == 2
    assert complete(layout, [c("A", True), c("B", False), c("C", None)]) is None


from dataclasses import replace
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_issue_retry import IssueSearch, decompose, distinct


def test_multiple_issues_without_assuming_outcomes():
    spec = decompose(
        "수사기관은 영장 없이 압수한 휴대전화의 전자정보를 별건 증거로 사용할 수 있다."
    )
    assert {"무영장압수", "전자정보", "별건영장", "관련성"} <= set(spec["issues"])
    assert "truth" not in spec
    with pytest.raises(ValueError):
        decompose(" ")


def test_retries_are_bounded_and_repeatable():
    u = Unit("a", "12도2", "", "검사는 기록을 제출할 수 있다.", "p1", "2018-01-01", "discovery")
    sources = {k: replace(u, key=k) for k in ("a", "b")}
    query = IssueSearch(sources, "2019-01-01")
    assert distinct(["b", "a"], sources, 5) == ["b"]
    text = "피고인은 기록을 제출할 수 없다."
    r = query.search(text)
    assert r == query.search(text) and len(r["retries"]) == 2
    assert r["examined"] <= 56 and "actors" in r["ranking"][0]["mismatch"]
    with pytest.raises(ValueError):
        IssueSearch(sources, "2017-01-01")
    with pytest.raises(ValueError):
        query.search(text, prior=["unavailable"])


def test_complete_match_stops_before_retry():
    u = Unit("a", "1", "", "법원은 기록을 보관하여야 한다.", "l1", "2018-01-01", "new")
    assert not IssueSearch({"a": u}, u.day).search(u.text)["retries"]


def test_pilot_topics_never_imply_book_provenance():
    from law_rag.reasoning.exam_commentary_audit import audit
    from law_rag.reasoning.exam_commentary import Commentary

    c = dict(analysis=dict(existing=dict(topics=dict(hearsay=dict(date_review=True)))))
    info = audit(Commentary(None), [], dict(records=[dict(checks=[c])]))
    assert info["review_links"]["hearsay"] == 1
    assert info["source_coverage"] == "unmeasured" and info["textbook_files"] == 0


def test_chapter_audit_does_not_export_private_data():
    from law_rag.reasoning.exam_commentary_audit import audit
    from law_rag.reasoning.exam_commentary import Commentary

    books = Commentary(None)
    books.sources["doc"] = "hash"
    books.rows.append(
        dict(source="hash", page=4, targets=["a"], position=["author"], status="unresolved")
    )
    data = dict(
        manifest=dict(document_id="doc", edition="private edition", expected_chapters=["A1", "B2"]),
        pages=[dict(page_number=4, chapter="A1", text="private book")],
    )
    r = audit(books, [(data, "2018-01-01", "textbook")], dict(records=[]))
    assert r["editions"][0]["linked_chapters"] == 1
    assert "private book" not in str(r) and "private edition" not in str(r)
