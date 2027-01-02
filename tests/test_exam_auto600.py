from dataclasses import replace
from copy import deepcopy
from types import SimpleNamespace
import pytest
from law_rag.reasoning.auto600 import Reader, Integrated
from law_rag.reasoning.integrated274_core import Query

Q = Query("검사가 신청한 경우 법원은 자료를 확인할 수 있다.", "2016-01-01")


def doc(text, k="a"):
    return dict(
        day="2013-01-01",
        key=k,
        ref=k,
        heading="",
        body="【이 유】\n" + text,
        summary="",
    )


def initial(state="UNKNOWN", review=False, stop="unresolved", proofs=None):
    return SimpleNamespace(
        decide=lambda *a: (
            dict(state=state, proofs=proofs or [], review=review),
            dict(stop=stop),
        )
    )


def test_live_integration_and_authority_check():
    r = Reader([doc(Q.text)])
    c, log = Integrated(initial(), r, authority=lambda k: k == "a").decide(
        Q, None, None
    )
    assert c["state"] == "TRUE" and log["stop"] == "proved"
    r.verify(Q, c["proofs"][0])
    c, log = Integrated(initial(), r, authority=lambda _: False).decide(Q, None, None)
    assert c["state"] == "UNKNOWN" and log["court_hold"] == "source_review"


@pytest.mark.parametrize("field", ["topic", "goal", "context", "hold"])
def test_no_partial_context(field):
    q = replace(Q, **{field: "held"})
    app = Integrated(initial(), None)
    assert app.decide(q, None, None) == initial().decide(q, None, None)


def test_old_veto_survives():
    for app in (initial(review=True), initial(stop="scope"), initial(state="CONFLICT")):
        assert Integrated(app, None).decide(Q, None, None) == app.decide(Q, None, None)


def test_conflict_blocks_instead_of_overwriting():
    old = Reader([doc(Q.text)]).decide(Q)[0]
    negative = Reader([doc(Q.text.replace("있다", "없다"), "b")])
    prior = initial(state="TRUE", stop="proved", proofs=old["proofs"])
    c, log = Integrated(prior, negative).decide(Q, None, None)
    assert log["stop"] == "conflict" and c["review"] and c["state"] == "CONFLICT"
    assert {p["truth"] for p in c["proofs"]} == {True, False}


def test_tampering_detected_even_if_identifier_is_right():
    r = Reader([doc(Q.text)])
    p = r.decide(Q)[0]["proofs"][0]
    for field, value in (("truth", False), ("method", "foreign"), ("request", "other")):
        with pytest.raises(ValueError):
            r.verify(Q, dict(p, **{field: value}))
    broken = deepcopy(p)
    broken["trace"][0]["span"][0] += 1
    with pytest.raises(ValueError):
        r.verify(Q, broken)


@pytest.mark.parametrize("stage", [588, 594, 600])
def test_replay_is_complete(stage):
    from tools.measure588 import DATA, SOURCES
    import json

    report = json.loads((DATA / f"exam_auto{stage}.json").read_bytes())
    assert report["stage"] == stage and report["source"] == SOURCES
    assert sum(report["retrieval"]["breakdown"].values()) == 26
    assert sum(report["sample"].values()) == 64
    routes = report.get("integration", {})
    if stage == 600:
        assert set(routes) == {"strict564", "strict600", "court564", "court600"}
    for years in [report["years"], *routes.values()]:
        assert set(years) == {"2014", "2019", "2020"}
        for y, n in (("2014", 84), ("2019", 79), ("2020", 80)):
            row = years[y]
            assert n == row["claims"] == sum(row["stops"].values())
            assert 0 <= row["correct"] <= row["answered"] <= row["questions"] == 20
            assert row["confirmed"] >= row["agreement"]["compared"]
            assert sum(row["unresolved_per_question"].values()) == 20
            assert row["answered"] <= row["unresolved_per_question"].get("0", 0)
