from types import SimpleNamespace
import pytest
from law_rag.reasoning.exam_all_claims import complete
from law_rag.reasoning.exam_composite import Split


def c(name, v):
    return dict(
        label=name,
        state={True: "TRUE", False: "FALSE", None: "UNKNOWN"}[v],
        proofs=(
            [dict(ids=["ref"], trace=[{"id": "ref"}], hashes=["hash"], truth=v)]
            if v is not None
            else []
        ),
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


def test_full_opinion_binding_and_separate_review():
    from law_rag.reasoning.exam_reason_catalog import build, dated
    from law_rag.reasoning.exam_authority_catalog import authority

    t = "신청이 있는 경우에는 법원은 기록의 열람을 허용하여야 한다."
    row = dict(
        판례정보일련번호=1,
        선고일자=20190101,
        사건번호="18도3",
        법원명="대법원",
        전문="【이 유】" + t + " 반대의견은 심문하여야 한다.",
        판결요지=t,
        판결유형="전원합의체",
    )
    allowed = {"p1": ["18도3", "2019-01-01"]}
    data = build([row], allowed)
    assert not dated(data, allowed, "2018-12-31")[0]
    docs, stats = dated(data, allowed, "2019-01-01")
    assert stats["corroborated"] == stats["principle"] == stats["guarded"] == 1
    assert docs["p1"]["spans"][0]["text"] == t
    u = Unit("p1.1", "18도3", "제목", t, "p1", "2019-01-01", "precedent_review")
    assert authority(u, docs["p1"]) == "opinion_review"
    assert not build([dict(row, 법원명="지방법원")], allowed)
    docs["p1"]["spans"][0]["text"] += "더"
    with pytest.raises(ValueError):
        dated(data, allowed, "2019-01-01")


def test_only_reviewed_whole_and_compatible_for_follow_up():
    from law_rag.reasoning.exam_authority_catalog import candidate

    h = dict(eligible=True, whole=True, mismatch=[], quality=0.4, length=150)
    assert candidate(dict(ranking=[h])) == h
    for change in (
        dict(eligible=False),
        dict(whole=False),
        dict(mismatch=["timing"]),
        dict(length=240),
    ):
        assert candidate(dict(ranking=[dict(h, **change)])) is None


def test_recheck_original_and_competing_proofs():
    from law_rag.reasoning.exam_authority_review import decide, screen
    from law_rag.reasoning.exam_live import digest

    u = Unit("a", "12도2", "", "진술", "p1", "2018-01-01", "precedent_review")
    p = dict(
        truth=True,
        method="scope_pair",
        ids=["a"],
        hashes=[digest(u.text)],
        trace=[dict(id="a", source=u.source, day=u.day)],
    )
    g = SimpleNamespace(
        day=u.day,
        units={"a": u},
        tiers={"a": "reviewed"},
        index=SimpleNamespace(asof=SimpleNamespace(engine=SimpleNamespace(sources={"a": u}))),
    )
    claim = dict(c("A", True), proofs=[p])
    report = dict(requested=["precedent"])
    assert len(decide(claim, report, [p], g)["proofs"]) == 1
    r = decide(claim, report, [dict(p, truth=False)], g)
    assert r["state"] == "CONFLICT" and r["review"]
    assert decide(claim, dict(requested=["다수설"]), [], g)["state"] == "UNKNOWN"
    for tier in ("opinion_review", "change_review", "discovery"):
        g.tiers["a"] = tier
        assert decide(claim, report, [], g)["state"] == "UNKNOWN"
    with pytest.raises(ValueError):
        screen(dict(p, hashes=["other"]), g)
    g.day = "2017-01-01"
    assert screen(p, g) == "date"


def test_development_keys_wait_for_both_locks(monkeypatch, tmp_path):
    from tools import score_authorities as sc

    years = []
    monkeypatch.setattr(sc.prior, "paper", lambda folder, y: (dict(year=y), None))
    monkeypatch.setattr(sc, "read", lambda path: {})

    def verify(b, *args):
        years.append(b["year"])
        if len(years) == 2:
            raise ValueError("second lock changed")

    monkeypatch.setattr(sc, "verify", verify)
    with pytest.raises(ValueError, match="second lock changed"):
        sc.grade(*([tmp_path] * 5))
    assert years == [2019, 2020]


def test_independent_matrix_only_even_if_all_completions_pick_same_choice():
    layout = Split(
        "matrix",
        tuple("ABC"),
        tuple("abc"),
        ((True, True, False), (True, False, True), (False, True, True), (False, False, False)),
    )
    checks = [c("A", True), c("B", True), c("C", None)]
    assert layout.feasible([True, True, None]) == [1]
    assert complete(layout, checks) is None
    checks[2] = c("C", False)
    assert complete(layout, checks) == 1
    checks[2]["review"] = True
    assert complete(layout, checks) is None
    checks[2]["review"] = False
    checks[2]["proofs"][0]["trace"] = []
    assert complete(layout, checks) is None


def test_locked_comparison_and_public_metrics():
    from tools.run_authorities import ARMS, DATA, read, digest
    from tools.score_contribution import pct

    for y in (2019, 2020):
        old = read(DATA / f"exam_transfer162_lock_{y}.json")
        lock = read(DATA / f"exam_authorities_lock_{y}.json")
        metrics = read(DATA / f"exam_authorities_metrics_{y}.json")
        assert lock["predictions"]["legacy162"] == old["predictions"]["integrated"]
        assert lock["baseline"] == old["result"]
        assert metrics["lock"] == digest(lock) and metrics["year"] == y
        stats = metrics["diagnostics"]["stats"]
        assert (
            stats["open162"] + stats["confirmed162"] == stats["claims"] == metrics["all"]["claims"]
        )
        assert (
            stats["confirmed162"] + stats["additional"] - stats["withdrawn"]
            == metrics["all"]["confirmed"]
        )
        for group in ("all", "distinct"):
            scores = metrics[group]["scores"]
            assert set(scores) == set(ARMS)
            for arm, s in scores.items():
                assert (
                    s["correct"] <= s["answered"]
                    and s["answered"] + s["abstained"] == s["questions"]
                )
                assert s["percent"] == pct(s["correct"], s["questions"])
    comp = read(DATA / "exam_authorities_comparison.json")
    assert comp["scores"]["before"] == read(DATA / "exam_readiness_probe.json")["issue_to_body"]
    for k in ("retried", "fusion"):
        changes = comp["changes"]
        assert (
            comp["scores"][k]["top5"]
            == comp["scores"]["before"]["top5"]
            + changes["before_to_" + k + "_won"]
            - changes["before_to_" + k + "_lost"]
        )
