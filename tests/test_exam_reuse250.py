from types import SimpleNamespace
from law_rag.reasoning.reuse_rules import Registry, signature
from law_rag.reasoning.reuse_crosscheck import compare
from law_rag.reasoning.exam_live import digest
from tools.rank_reuse250 import order
from law_rag.reasoning.reuse_probes import probes, variants
from law_rag.reasoning.reuse_audit import scan, overlap, audit
from law_rag.reasoning.reuse_crosscheck import inspect
from tools.run_reuse250 import eligible, validate_rank, SEARCH, read, REVISION
import pytest

CLAUSE = "형사소송법 제123조 제1항에 따라 특별한 사정이 없는 한 당사자는 서류를 열람할 수 있다"


def sandbox(text=CLAUSE):
    doc = dict(
        day="2010-01-01",
        ref="2010도123",
        kind="판결",
        issue="열람 허용 여부(적극)",
        summary=text + ".",
        body="【이유】 " + text + ".",
    )
    tl = SimpleNamespace(docs={"p1": doc}, held=set())
    return SimpleNamespace(
        tl=tl, titles={"p1": doc["issue"]}, alerts={}, dispositions={}, law=lambda k, **kw: None
    )


def test_signature_preserves_guard():
    assert signature("할수없다면할수있다") == ("할수없다면", True)
    assert signature("할수있어야한다")[1] is None


def test_whole_holding():
    b = sandbox()
    b.law = lambda k, p, since: dict(id=k, day=since, hash="test")
    r = Registry(b)
    assert r.prove(CLAUSE)[0]["truth"]
    assert not r.prove(CLAUSE.replace("있다", "없다"))[0]["truth"]
    assert not r.prove(CLAUSE.replace("특별한 사정이 없는 한", ""))
    b.alerts["p1"] = True
    assert not r.prove(CLAUSE)
    b.alerts.clear()
    b.tl.docs["p1"]["body"] += "!"
    with pytest.raises(ValueError):
        r.prove(CLAUSE)


@pytest.mark.parametrize("end,status", [("있다", "aligned"), ("없다", "conflict_review")])
def test_same_page_review(end, status):
    b = sandbox()
    b.day = "2019-01-01"
    b.law = lambda k, p, since: dict(id="cpa." + k, day=since, hash="test")
    r = Registry(b)
    line = "“" + CLAUSE.replace("있다", end) + "”"
    note = dict(
        passage=digest(line), issued="2014-01-01", targets=["p1", "cpa.123.1"], status="unresolved"
    )
    assert compare(r, note, line) == status
    assert compare(r, dict(note, targets=["p1"]), line) == "unresolved"
    assert compare(r, dict(note, status="ocr_review"), line) == "ocr_review"
    with pytest.raises(ValueError):
        compare(r, note, line + "!")


def test_rerank_union_and_ties():
    ranks = dict(bm25=["b", "a"], dense=["c", "b"])
    scores = dict(b=0.3, a=0.3, c=0.9)
    assert order(ranks, scores)["legal"] == ["c", "a", "b"]
    assert ranks["bm25"] == ["b", "a"]
    with pytest.raises(ValueError):
        order(ranks, dict(scores, extra=0.9))


def test_probe_does_not_score_abstention_as_reversal():
    raw = "피고인이할수있다"
    path = dict(
        method="appeal_evidence",
        truth=True,
        assertion=dict(effect=(4, 9), positive=True, slots=[("actor", (0, 4), "")]),
    )
    pairs = list(variants(raw, path))
    assert ("effect", "피고인이할수없다", False) in pairs
    engine = SimpleNamespace(review=lambda q, keys: ([], {}))
    stats = probes(engine, [(raw, [], path)])["by_kind"]
    assert stats["drop"]["pass"] == 1 and stats["effect"]["abstain"] == 1


@pytest.mark.parametrize(
    "source",
    [
        "from tools.score_joint190 import summarize",
        "x=case['gold']",
        "r=entry.choice_index",
        "x='keys.html'",
        "import tools.score_joint190",
    ],
)
def test_leak_guard(source):
    with pytest.raises(ValueError):
        scan(source)


def test_literality_does_not_double_count():
    assert overlap("가나다라마바사아자차", {"가나다라마바사아", "다라마바사아자차"}) == 1
    assert audit(["가 나 다", "가나다"])["duplicates"] == 1


def test_registered_annotation():
    b = sandbox()
    b.tl.day = b.day = "2019-01-01"
    b.current = dict(day=b.day, rows={"cpa.123.1": {}})
    b.law = lambda k, p, since: dict(id="cpa." + k, day=since, hash="test")
    data = dict(
        schema_version="0.1.0",
        manifest=dict(
            document_id="local",
            title="예시",
            edition="1",
            source_type="authored_fixture",
            rights_status="authored",
            page_start=1,
            page_end=1,
        ),
        pages=[
            dict(
                page_number=1,
                printed_page_label="1",
                text=f"대법원 2010도123 판결은 “{CLAUSE}”라고 설명한다.",
            )
        ],
    )
    source = dict(data=data, author="검사예시", issued="2015-01-01", chapters={"1": "절차"})
    stats = inspect(Registry(b), [source])
    assert stats["guard_deletions"] > 0
    assert stats["documents"] == 1 and stats["annotations"] == {"aligned": 1}
    with pytest.raises(ValueError):
        inspect(Registry(b), [dict(source, issued="2021-01-01")])


def test_other_acts_and_history_gaps_veto():
    claim = "다른법 제5조 및 " + CLAUSE
    b = sandbox(claim)
    b.law = lambda k, p, since: dict(id=k, day=since, hash="test")
    assert not Registry(b).prove(claim)
    b = sandbox()
    b.law = lambda *a, **kw: None
    assert not Registry(b).prove(CLAUSE)


def test_preserve_review_and_context():
    c = dict(proofs=[], state="UNKNOWN")
    assert not eligible(c, {}, "held")
    assert eligible(c, dict(context=""), "no_schema")
    for row, d in [
        (dict(c, review=True), {}),
        (c, dict(context="필요")),
        (dict(c, proofs=[1]), {}),
    ]:
        with pytest.raises(ValueError):
            eligible(row, d, "no_schema")


def test_retrieval_cannot_change_baseline(monkeypatch):
    from tools import run_reuse250 as r

    monkeypatch.setattr(r, "assertions", lambda b: [("k", dict(context="", claim="문장"))])
    b = {"year": 2020}
    ident = digest("문장")
    book = SimpleNamespace(day="2020-01-01", tl=SimpleNamespace(docs={"p": {"day": "2010-01-01"}}))
    ranks = dict(bm25=["p"], dense=["p"])
    search = dict(day=book.day, results={"k": dict(query=dict(identity=ident), ranks=ranks)})
    row = dict(
        model=REVISION,
        year=2020,
        batch=digest(b),
        source=digest(read(SEARCH)),
        ranks={ident: dict(**ranks, legal=["p"], fusion=["p"])},
    )
    validate_rank(row, b, search, book)
    row["ranks"][ident]["legal"] = ["x"]
    with pytest.raises(ValueError):
        validate_rank(row, b, search, book)


def test_conflicting_conclusions_block_both_polarities():
    b = sandbox()
    b.law = lambda k, p, since: dict(id=k, day=since, hash="test")
    other = sandbox(CLAUSE.replace("있다", "없다"))
    b.tl.docs["p2"] = dict(other.tl.docs["p1"], ref="2010도124")
    b.titles["p2"] = b.titles["p1"].replace("적극", "소극")
    index = Registry(b)
    assert len(next(iter(index.index.values()))) == 2
    assert not index.prove(CLAUSE)
    assert not index.prove(CLAUSE.replace("있다", "없다"))


def test_prediction_code_avoids_scoring_imports():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    for path in [
        root / "tools/run_reuse250.py",
        root / "tools/rank_reuse250.py",
        root / "law_rag/reasoning/reuse_probes.py",
    ]:
        scan(path.read_text(encoding="utf8"))


def test_score_requires_sealed_predictions(tmp_path, monkeypatch):
    from tools import score_reuse250 as s

    lock = dict(role="development", version=250, code="old", baseline=digest(read(s.base.LOCK)))
    monkeypatch.setattr(s, "LOCK", tmp_path / "expected")
    s.persist(s.LOCK, lock)
    s.persist(tmp_path / "lock250", lock)
    monkeypatch.setattr(s, "batch", lambda *a: pytest.fail("opened scoring material too soon"))
    with pytest.raises(ValueError, match="unregistered"):
        s.score(tmp_path, tmp_path)


def test_250_registered_accounting():
    from tools.run_reuse250 import LOCK, DATA, base, code

    lock = read(LOCK)
    result = read(DATA / "exam_reuse250_scores.json")
    assert lock["code"] == code() and lock["role"] == "development"
    assert lock["baseline"] == digest(read(base.LOCK))
    assert result["lock"] == digest(lock)
    assert (
        set(lock["predictions"])
        == set(lock["rankings"])
        == set(result["years"])
        == {"2019", "2020"}
    )
    assert result["overall"]["244"] == read(DATA / "exam_compound244_scores.json")["overall"]["244"]
    new = result["overall"]["250"]
    assert new["claims"] == lock["audit"]["claims"]
    assert new["answered"] == new["unresolved_per_question"]["0"]
    assert new["claims"] - new["confirmed"] == sum(
        int(k) * n for k, n in new["unresolved_per_question"].items()
    )
    assert all(not t["lost"] and not t["reversed"] for t in result["transitions"].values())
    for row in result["diagnostics"].values():
        probe = row["perturbations"]
        assert probe["seeds"] == row["standalone"]["bm25"]
        assert probe["pairs"] == sum(sum(v.values()) for v in probe["by_kind"].values())
        assert row["sources"]["usable"] <= row["sources"]["rules"]
    r = result["retrieval"]
    for hits in r["hits"].values():
        assert 0 <= hits["1"] <= hits["5"] <= hits["20"] <= r["references"] <= r["queries"]
