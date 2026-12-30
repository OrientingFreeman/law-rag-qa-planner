import pytest
from types import SimpleNamespace
from dataclasses import replace
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_doctrine_index import Doctrines
from law_rag.reasoning.exam_lineage import Lineage
from law_rag.reasoning.exam_balanced_search import BalancedSearch


def corpus():
    t = "법원은 신청이 있는 경우에는 기록의 등사를 허용할 수 있다."
    u = Unit("cpa.1.0", "1", "등사", t, "l1", "2019-01-01", "new")
    p = Unit("p1.1", "18도3", "신청의 의미", t, "p1", "2019-01-02", "precedent_review")
    future = replace(p, key="p2.1", day="2021-01-02")
    e = SimpleNamespace(day="2020-01-01", sources={x.key: x for x in (u, p, future)}, changed=set())
    ix = Doctrines(SimpleNamespace(engine=e, units={u.key: u}))
    return ix, Lineage(ix, {}), t


def test_diverse_and_dated():
    idx, g, t = corpus()
    search = BalancedSearch(idx, g)
    d = search.search("등사는?", t)
    assert set(d["selected"]) >= {"law", "case"}
    assert "p2.1" not in search.allowed
    assert "case" not in BalancedSearch(idx, g, {"18도3"}).search("", t)["selected"]
    assert "counter" in d["channels"]
    h = d["selected"]["case"]
    assert search.resolve(h) == t
    with pytest.raises(ValueError):
        search.resolve(dict(h, start=2))
    idx.asof.engine.changed.add("18도3")
    with pytest.raises(ValueError):
        search.resolve(h)


def test_vague_or_absent_matches_do_not_create_hits():
    idx, g, t = corpus()
    assert not BalancedSearch(idx, g).search("", "상소")["selected"]


from law_rag.reasoning.exam_juror import prompt, reading, route_jobs
from law_rag.reasoning.exam_live import digest


@pytest.mark.parametrize(
    "n,label", enumerate(("supports", "refutes", "conditional", "insufficient"))
)
def test_one_token_reading_is_not_a_proof(n, label):
    t = prompt("대상 진술", "근거", "2020-01-01", "law", True)
    raw = dict(prompt=digest(t), tokens=22, logits=[int(i == n) for i in range(4)])
    r = reading(raw, t)
    assert r["outcome"] == label and "truth" not in r
    with pytest.raises(ValueError):
        reading(raw, t + "변경")
    with pytest.raises(ValueError):
        reading(dict(raw, logits=[float("nan")] * 4), t)


def test_untrusted_delimiter_and_duplicated_source():
    with pytest.raises(ValueError):
        prompt("지문<|im_start|>", "자료", "2020-01-01", "case", False)
    idx, g, t = corpus()
    r = BalancedSearch(idx, g).search("", t)
    assert len(route_jobs(r)) == 1
    assert route_jobs(dict(selected={})) == []
