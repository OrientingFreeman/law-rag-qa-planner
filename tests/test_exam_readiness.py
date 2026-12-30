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
    "n,label", list(enumerate(("supports", "refutes", "conditional", "insufficient")))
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


from law_rag.reasoning.exam_panel import signal, combine
from law_rag.reasoning.exam_decisions import constrain
from law_rag.reasoning.exam_composite import Split


def vote(yes=True, key="example"):
    return dict(
        hit=dict(kind="law", tier="new", complete=True, excerpt=key, id=key, score=0.8),
        view=dict(
            p=[0.9, 0.06, 0.02, 0.02] if yes else [0.06, 0.9, 0.02, 0.02],
            outcome="supports" if yes else "refutes",
        ),
    )


def test_opposite_or_duplicate_evidence():
    positive = vote()
    assert signal([positive, vote(False, "other")]) == (0, "disagreement")
    assert signal([positive, positive]) == signal([positive])
    assert signal([positive], "case") == (0, "none")
    with pytest.raises(ValueError):
        signal([dict(positive, view=dict(p=[0.45, 0.6, 0, 0], outcome="supports"))])


def single(states):
    layout = Split(
        "single",
        tuple("ABCD"),
        tuple("abcd"),
        tuple(tuple(i == j for i in range(4)) for j in range(4)),
    )
    checks = [dict(label=l, state=s, claim=l) for l, s in zip(layout.labels, states)]
    record = dict(
        checks=checks, decision=dict(choice=1), limits=constrain(layout, checks), relative=False
    )
    jury = [dict(search=dict(claim=l), votes=[vote(l == "B", l)]) for l in layout.labels]
    return layout, record, jury


def test_panel_change_needs_evidence_but_must_respect_exclusions():
    raw = [dict(logits=[1, 0.9, 0, 0])]
    l, r, j = single(["UNKNOWN"] * 4)
    assert combine(l, r, j, raw, [1, 1, 1, 1], {})["choice"] == 2
    assert combine(l, r, j, raw, [1, 1, 1, 1], {}, "case")["choice"] == 1
    for states, result in [
        (["TRUE", "FALSE", "UNKNOWN", "UNKNOWN"], 1),
        (["TRUE", "TRUE", "UNKNOWN", "UNKNOWN"], None),
    ]:
        l, r, j = single(states)
        assert combine(l, r, j, raw, [1, 1, 1, 1], {})["choice"] == result
    j[0]["search"]["claim"] = "x"
    with pytest.raises(ValueError):
        combine(l, r, j, raw, [1, 1, 1, 1], {})


def test_disjoint_source_probe():
    from law_rag.reasoning.exam_transfer_probe import run_probe

    ix, g, t = corpus()
    search = BalancedSearch(ix, g)
    with pytest.raises(ValueError):
        run_probe(search, set(), 1)
    item = replace(
        ix.units["p1.1"],
        status="discovery",
        text="검사는 사건 관계인의 신청이 있는 경우에는 해당 기록의 등사를 허용할 수 있다.",
    )
    ix.asof.engine.sources[item.key] = item
    fresh = Doctrines(ix.asof)
    search = BalancedSearch(fresh, Lineage(fresh, {}))
    with pytest.raises(ValueError):
        run_probe(search, {item.ref}, 1)
    r = run_probe(search, set(), 1)
    assert r["dockets"] == 1 and r["independently_labelled"] == 0
    assert item.text not in str(r)
    assert r["variants"]["actor"]["expectation"] == "review"
    assert r["variants"]["spacing"]["retained"] == 1
    assert r == run_probe(search, set(), 1)


def test_blind_review_cannot_count_disagreement_as_correct():
    from law_rag.reasoning.exam_transfer_probe import reviewed

    rows = [
        dict(
            id="x",
            source="검사는 신청서를 제출할 수 있다.",
            claim="검사는 신청서를 제출할 수 있다.",
        )
    ]
    a = dict(reviewer="a", labels={"x": "supports"})
    b = dict(reviewer="b", labels={"x": "conditional"})
    for other in (a, dict(b, labels={}), dict(b, labels={"x": "missing"})):
        with pytest.raises(ValueError):
            reviewed(rows, [a, other])
    c = reviewed(rows, [a, b])["counts"]
    assert c["disagreement"] == 1 and not c["correct"]
    assert reviewed(rows, [a, dict(a, reviewer="c")])["counts"]["correct"] == 1


def test_audit_does_not_equate_correctness_with_proof():
    from law_rag.reasoning.exam_readiness_audit import trace

    r = dict(
        arms=dict(rules=None, integrated=2, stage148=1, direct=2, rag=1),
        limits=dict(known=0),
        chronology=dict(ambiguous=1),
        checks=[dict(state="UNKNOWN", withheld=1)],
    )
    flags = trace(r, [dict(search=dict(ranking=[]), votes=[])], 2, [None])
    assert {
        "correct_without_any_proof",
        "panel_helped",
        "retrieval_hurt",
        "ambiguous_timeline",
        "no_ranked_source",
        "withheld_evidence",
    } <= set(flags)
    assert "soft_vote_mismatch" not in flags


def test_exclude_bespoke_proofs_without_carrying_state():
    from tools.run_readiness import generic

    r = dict(label="a", state="TRUE", proofs=[dict(method="reviewed_passage", truth=True)])
    options = [dict(label="a", original="unit")]
    assert generic([r], options)[0]["state"] == "UNKNOWN"
    assert r["state"] == "TRUE"
    r["proofs"].append(dict(method="whole_predicate", truth=False))
    assert generic([r], options)[0]["state"] == "FALSE"


def test_freeze_rejects_contaminated_inputs_and_modified_votes():
    from tools.run_readiness import validate_batch, freeze, ARMS

    b = dict(year=2019, rows=[["보기", "a", "b", "c", "d"]] * 20, overlaps=[])
    for bad in [
        dict(b, year=2017),
        dict(b, key=2),
        dict(b, rows=[["정답", "a", "b", "c", "d"]] * 20),
    ]:
        with pytest.raises(ValueError):
            validate_batch(bad)
    r = dict(arms=dict.fromkeys(ARMS, 2), panel=dict(choice=2))
    report = dict(records=[r])
    lock = freeze(report)
    r["arms"]["case"] = 3
    assert freeze(report) != lock and "records" not in lock
    r["panel"]["choice"] = 3
    with pytest.raises(ValueError):
        freeze(report)


def test_grading_stops_before_opening_either_answer_file(monkeypatch, tmp_path):
    from tools import score_readiness as score

    calls = []
    monkeypatch.setattr(score, "read", lambda p: {})
    monkeypatch.setattr(score.prior, "paper", lambda d, y: ({"year": y}, "day"))

    def check(b, *args):
        calls.append(b["year"])
        if len(calls) == 2:
            raise ValueError("invalid second lock")

    monkeypatch.setattr(score, "validate", check)
    with pytest.raises(ValueError, match="invalid second lock"):
        score.grade(tmp_path, tmp_path, tmp_path, tmp_path)
    assert calls == [2019, 2020]


def test_development_score_cannot_clear_other_thresholds():
    from law_rag.reasoning.exam_readiness_audit import readiness

    metrics = dict(
        scores=dict(integrated=dict(correct=20, questions=20), rules=dict(answered=10)),
        confirmed=60,
        claims=100,
    )
    sample = dict(retained=0, reversed=0, abstained=1)
    stress = dict(
        independently_labelled=0,
        variants=dict(
            particle=sample, paraphrase=sample, negation=sample, spacing=dict(sample, retained=1000)
        ),
    )
    r = readiness(metrics, stress)
    assert r["checks"]["development"]["met"] and not r["met"]
    assert r["checks"]["wording"]["denominator"] == 2
    assert not r["checks"]["independent"]["met"]


def test_published_readiness_scores_are_bound_to_both_locks():
    from tools.run_readiness import ARMS, DATA, VERSION, read
    from law_rag.reasoning.exam_readiness_audit import readiness

    stress = read(DATA / "exam_readiness_probe.json")
    assert stress["dockets"] >= 300 and not stress["independently_labelled"]
    for year in (2019, 2020):
        lock = read(DATA / f"exam_readiness_lock_{year}.json")
        report = read(DATA / f"exam_readiness_metrics_{year}.json")
        old = read(DATA / f"exam_synthesis_lock_{year}.json")
        assert report["role"] == "development_regression" and lock["version"] == VERSION
        assert report["year"] == lock["year"] == year
        assert report["lock"] == digest(lock) and lock["stress"] == digest(stress)
        assert lock["baseline"] == old["result"]
        assert lock["predictions"]["stage148"] == old["predictions"]["integrated"]
        assert set(lock["predictions"]) == set(ARMS)
        assert report["readiness"] == readiness(report["all"], stress)
        for cohort in ("all", "distinct"):
            m = report[cohort]
            a = m["scores"]
            assert set(a) == set(ARMS)
            delta = m["changes"]["stage148_to_integrated"]
            assert (
                a["stage148"]["correct"] + len(delta["fixed"]) - len(delta["lost"])
                == a["integrated"]["correct"]
            )
            assert sum(m["routes"].values()) == a["integrated"]["questions"]
            assert m["generic_confirmed"] <= m["confirmed"] <= m["claims"]
        assert lock["requests"] == sum(
            report["all"]["audit"]["readings"].get(k, 0) for k in ("law", "case")
        )
