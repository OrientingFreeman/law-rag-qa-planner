import pytest

from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.exam_composite import Split


def task(stem):
    layout = Split("single", tuple("ABCD"), tuple("abcd"), ((True, False, False, False),))
    return Query.parse(stem, layout, dict(day="2020-01-01", claim="예시 명제", context=""))


def test_head_does_not_read_other_claims():
    assert task("옳은 것은? ㄱ. 감정허가장 ㄴ. 다수설") == task("옳은 것은?")
    assert not task("옳은 것은? ㄱ. 가장 좋은 방법").hold
    assert task("가장 옳은 것은?").hold == "relative"
    assert task("통설에 의하여 옳은 것은?").hold == "authority"
    assert (
        task("엄격한 증명의 대상이 되는 것(○)과 그렇지 않은 것(×)을 바르게 연결한 것은?").topic
        == "엄격한 증명의 대상"
    )


def test_query_has_no_exam_or_position_slots():
    a = task("옳은 것은?")
    assert a.key != Query(a.text, a.day, context="추가된 사실").key
    assert a.key != Query(a.text, "2018-01-01").key
    with pytest.raises(TypeError):
        Query("예시 명제", a.day, answer=3)


def test_audit_cannot_silently_reuse_old_votes():
    from tools.audit274 import compare, counts

    hit = dict(claim="k", state="TRUE", proofs=[dict(method="old", ids=["s"], hashes=["h"])])
    unknown = dict(claim="k", state="UNKNOWN", proofs=[])

    def row(c):
        return [dict(checks=[c])]

    prev = dict(
        batch="b",
        year=2020,
        audit=[dict(claim="k", source=dict(stop="scope"))],
        records={"268": row(hit), "independent": row(unknown)},
    )
    new = dict(
        batch="b",
        year=2020,
        audit=[dict(claim="k", stop="missing", routes={})],
        records=row(unknown),
    )
    assert counts(compare(prev, new))["all"]["unresolved"] == 1
    assert unknown["state"] == "UNKNOWN"
    with pytest.raises(ValueError):
        compare(prev, dict(new, records=[]))


def test_plans_do_not_supply_missing_context():
    from law_rag.reasoning.integrated274_routes import plan

    day = "2020-01-01"
    assert plan(Query("사실", day, hold="relative")) == ()
    assert plan(Query("사실", day, context="사례")) == ("application",)
    assert plan(Query("사실", day, topic="엄격한 증명의 대상")) == ("category",)
    assert "enactment" in plan(Query("지문채취", day))
    assert "enactment" not in plan(Query("감정", day))


from law_rag.reasoning.integrated274_proof import check_steps, resolve
from law_rag.reasoning.integrated274_routes import plan
from law_rag.reasoning.exam_live import digest


def support(value=True):
    return dict(
        method="local",
        truth=value,
        ids=["act"],
        hashes=["abc"],
        trace=[dict(id="act", day="2018-01-01", hash="abc")],
    )


def decide(*proofs):
    q = task("옳은 것은?")
    core = dict(paths={"primary": list(proofs[:1]), "application": []}, stop="", detail={})
    more = dict(
        paths={"guard": list(proofs[1:]), "passage": [], "statute": [], "opinion": []},
        detail=dict(routes=plan(q), blocked=[]),
    )
    return resolve(q, core, more)


def test_duplicate_evidence_cannot_outvote_counterproof():
    p = support()
    check, info = decide(p, dict(p, method="alternate"))
    assert check["state"] == "TRUE" and len(info["nodes"]) == len(info["edges"]) == 1
    assert len(next(iter(info["edges"].values()))["routes"]) == 2
    check, info = decide(p, p, support(False))
    assert check["state"] == "CONFLICT" and check["review"]
    assert decide()[0]["state"] == "UNKNOWN"


@pytest.mark.parametrize(
    "changes",
    [
        dict(trace=[]),
        dict(ids=["detached"]),
        dict(hashes=["different"]),
        dict(truth=1),
        dict(trace=[dict(id="act", day="2020-01-02")]),
        dict(query=digest("unrelated")),
        dict(claim_hash="different"),
    ],
)
def test_reject_invalid_witnesses(changes):
    with pytest.raises(ValueError):
        decide(dict(support(), **changes))


def test_signed_chain_blocks_cycles_and_opposite_premises():
    a = dict(input=[("base", True)], output=("middle", True), sources=["s"])
    b = dict(input=[("middle", True)], output=("effect", False), sources=["s"])
    assert check_steps([a, b], {"s"})
    for steps in [
        [b, a],
        [a, dict(b, input=[("middle", False)])],
        [a, dict(b, input=[("base", False)])],
        [a, a],
    ]:
        with pytest.raises(ValueError):
            check_steps(steps, {"s"})


def test_project_requires_every_independent_proof():
    from law_rag.reasoning.integrated274_isolation import project, isolated

    layout = Split(
        "single",
        tuple("abcd"),
        tuple("ABCD"),
        tuple(tuple(i == j for i in range(4)) for j in range(4)),
    )
    data = dict(day="2020-01-01", claim="A", context="공통 사실")
    q = isolated("옳은 것은? ㄱ. A ㄴ. B", layout, data)
    assert q.context == data["context"] and q.text == "A"
    checks = [
        dict(
            claim=c,
            label=l,
            state="TRUE" if c == "B" else "FALSE",
            proofs=[dict(truth=c == "B", ids=["s"], hashes=["h"], trace=[dict(id="s")])],
        )
        for c, l in zip(layout.claims, layout.labels)
    ]
    assert project(layout, checks) == 2
    for field in (
        dict(proofs=[]),
        dict(review=True),
        dict(state="CONFLICT"),
        dict(state="UNKNOWN"),
    ):
        assert project(layout, [dict(checks[0], **field), *checks[1:]]) is None
    with pytest.raises(ValueError):
        project(layout, [checks[0], *checks[:-1]])
    with pytest.raises(ValueError):
        project(layout, checks[:-1])


def test_stream_pin_and_coverage(tmp_path):
    from tools.run_integrated274 import verified, persist

    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    packet = dict(code="engine", day="date", answers={"q": {}})
    for directory in a, b:
        persist(directory / "stream", packet)
    assert verified(a, b, "stream", "engine", "date", {"q"}) == (packet["answers"], digest(packet))
    for source, version, day, keys in [
        (a, "engine", "date", {"q"}),
        (b, "old", "date", {"q"}),
        (b, "engine", "other", {"q"}),
        (b, "engine", "date", set()),
    ]:
        with pytest.raises(ValueError):
            verified(a, source, "stream", version, day, keys)
    (b / "stream").write_text("{}")
    with pytest.raises(ValueError):
        verified(a, b, "stream", "engine", "date", {"q"})


def test_score_rejects_unregistered_run_before_access(tmp_path, monkeypatch):
    from tools import score_integrated274 as sc

    monkeypatch.setattr(sc, "history", lambda *a: pytest.fail("premature history"))
    monkeypatch.setattr(sc, "key_marks", lambda *a: pytest.fail("premature key"))
    sc.persist(tmp_path / "lock274", dict(sc.read(sc.LOCK), role="sealed"))
    with pytest.raises(ValueError, match="unregistered"):
        sc.score(tmp_path, tmp_path, tmp_path)


def test_frozen_public_aggregates():
    from tools.run_integrated274 import code, LOCK, read, DATA

    lock = read(LOCK)
    assert lock["code"] == code() and set(lock["predictions"]) == {"2019", "2020"}
    scores = read(DATA / "exam_integrated274_scores.json")
    assert scores["lock"] == digest(lock)
    assert scores["transitions"]["268"] == dict(added=0, lost=0, reversed=0, shared=146)
    assert scores["gaps"]["all"] == dict(count=38, reproved=38, shared_source=38)
    assert scores["overall"]["268"] == scores["overall"]["274"]
    m = scores["overall"]["274"]
    assert (m["correct"], m["answered"], m["questions"], m["confirmed"], m["claims"]) == (
        32,
        32,
        40,
        146,
        159,
    )
    assert sum(d["proof_removals"] for d in scores["diagnostics"].values()) == 159
