from types import SimpleNamespace
import pytest
from law_rag.reasoning.reuse_rules import Registry, signature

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


from law_rag.reasoning.reuse_crosscheck import compare
from law_rag.reasoning.exam_live import digest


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


from tools.rank_reuse250 import order


def test_rerank_union_and_ties():
    ranks = dict(bm25=["b", "a"], dense=["c", "b"])
    scores = dict(b=0.3, a=0.3, c=0.9)
    assert order(ranks, scores)["legal"] == ["c", "a", "b"]
    assert ranks["bm25"] == ["b", "a"]
    with pytest.raises(ValueError):
        order(ranks, dict(scores, extra=0.9))


from law_rag.reasoning.reuse_probes import probes, variants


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


from law_rag.reasoning.reuse_audit import scan, overlap, audit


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
