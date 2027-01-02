import pytest
from tools.measure658 import verify


def test_reject_incomplete_or_duplicated_population():
    for rows in ([], [dict(claim="A")] * 42):
        with pytest.raises(ValueError):
            verify(rows)


def test_temporal_exclusion():
    from tools.measure658 import available

    docs = {
        k: dict(ref=k, day=d)
        for k, d in [("early", "2010"), ("later", "2016"), ("expired", "2012")]
    }
    assert available(dict(day="2014", hits=list(docs)), docs, {"expired": "2014"}) == [
        "early"
    ]


from law_rag.reasoning import evidence658 as e


def test_review_is_dated_and_expansion_is_bounded():
    body = (
        "【이유】 검사가 신청하면 결정할 수 있다. 이러한 경우 신청서를 제출해야 한다."
    )
    docs = {"a": {"body": body}, "b": {"body": body}}
    x = e.choose("이러한 경우 신청서를 제출해야 한다.", docs, ["b"])
    assert x.key == "b"
    p = e.expand(body, x.span)
    assert p.start < x.span.start and p.verify(body)
    assert not e.choose("신청서", docs, [])
    with pytest.raises(ValueError):
        e.expand(" " + body, x.span)


def test_explicit_roles():
    a = e.frames("검사가 영장을 청구하였다.")
    assert a and a == e.frames("영장이 검사에 의해 청구되었다.")
    assert not e.frames("영장이 청구되었다.")
    assert a != e.frames("피고인이 영장을 청구하였다.")


def test_qualifications():
    s = "원심은 이를 인정할 수 있다고 판단하였다."
    assert set(e.warnings(s + " 다만 예외가 있다.", e.Span(0, len(s), s))) == {
        "report",
        "qualification",
    }


def test_broader_is_not_equal_or_sibling():
    assert e.coverage({"부친"}, {"아버지"}) == 1
    assert 0 < e.coverage({"상소"}, {"항소"}) < 1
    assert e.coverage({"항소"}, {"상고"}) == 0
    assert e.coverage(set(), set()) == 0


def test_scoring_does_not_count_unknown_or_neutral():
    from tools.measure658 import evaluate

    assert evaluate({"x": [False, None, True, False]}, [False, True, None, True]) == {
        "x": dict(correct=1, wrong=1, hold=1, unscorable=1)
    }
    with pytest.raises(ValueError):
        evaluate({"x": []}, [False])


def test_conflict_and_integrity():
    assert e.consensus([True, False, True]) is None
    assert e.consensus([None, False]) is False
    assert e.consensus([None, 1]) is None
    q = "검사가 신청한 경우에는 결정할 수 있다."
    body = "【이유】 " + q
    doc = {"k": {"body": body}}
    (c,) = e.shortlist(q, doc, ["k"])
    assert e.inspect(q, c, body).reason
    with pytest.raises(ValueError):
        e.inspect(q, c, body + " ")
    with pytest.raises(ValueError):
        e.shortlist(q, doc, ["k"], 0)


def test_exact_replay_still_requires_active_source():
    from tools.measure658 import trace

    q = "검사가 청구한 경우 법원은 심리할 수 있다."
    docs = {"a": {"body": "【이유】 " + q}}
    (c,) = e.shortlist(q, docs, ["a"])
    loc = {("a", c.span.start, c.span.end)}
    assert trace(q, docs, ["a"], set())[0] is None
    assert trace(q, docs, ["a"], loc)[0] is True
    assert trace(q.replace("검사", "피고인"), docs, ["a"], loc)[0] is None
    assert trace(q, docs, [], loc)[0] is None


def test_screen_does_not_promote_report_or_qualifier():
    q = "검사가 청구한 경우 법원은 심리할 수 있다."
    docs = {"a": {"body": "【이유】 " + q + " 다만 별도의 규정이 있다."}}
    assert q not in [c.span.text for c in e.shortlist(q, docs, ["a"])]
    docs["a"]["body"] = "【이유】 원심은 이를 인정할 수 있다고 판단하였다."
    assert not e.shortlist("인정할 수 있다.", docs, ["a"])


def test_untrusted_review_and_cache(tmp_path):
    import json
    from tools.measure658 import notes_for, infer, digest
    from law_rag.reasoning.exam_nli_model import REVISION

    (tmp_path / "review.json").write_text("{}")
    with pytest.raises(ValueError):
        notes_for(tmp_path, [])
    job = ("근거", "명제")
    path = tmp_path / (digest([REVISION, [job]]) + ".json")
    path.write_text(json.dumps({"results": [], "seal": "stale"}))
    with pytest.raises(ValueError, match="unbound"):
        infer({"a": job}, tmp_path, tmp_path)


def test_snapshot_counts_every_abstention():
    import json
    from tools.measure658 import DATA

    data = json.loads((DATA / "exam_evidence658.json").read_bytes())
    assert sorted(data) == list(map(str, range(651, 659)))
    assert sum(data["651"]["population"].values()) == 42
    assert sum(r["n"] for r in data["652"].values()) == 42
    assert all(sum(r.values()) == 42 for r in data["656"]["scores"].values())
    assert data["657"]["scores"]["replay"] == {"hold": 42}
    full = data["658"]
    assert set(full["stats"]) == {"2014", "2019", "2020"}
    assert sum(r["total"] for r in full["stats"].values()) == 243
    for y, r in full["stats"].items():
        assert r.get("context_hold", 0) + r["model_inputs"] == r["total"]
        assert sum(v for k, v in r.items() if k.startswith("reason_")) == r["examined"]
        assert r["examined"] == 10 * r["model_inputs"]
        assert r["topic_only_review"] <= r["reason_law_missing"]
        for arm in full["scores"].values():
            assert sum(arm[y].values()) == r["total"]
        assert full["scores"]["proof"][y]["abstained"] == r["total"]
    for key, n in (("correct", 49), ("incorrect", 15), ("abstained", 179)):
        assert sum(r[key] for r in full["scores"]["model"].values()) == n
