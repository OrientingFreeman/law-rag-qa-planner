from dataclasses import replace
from types import SimpleNamespace as NS
import pytest

from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.review444_gate import Scene, eligibility, reconsider
from law_rag.reasoning.review444_index import Reader, digest, read, prove
from law_rag.reasoning.review444_degree import STANDARD
from law_rag.reasoning.effect438_remedy import OBJECTION
from tools import run_review444 as run, score_review444 as grade
from test_exam_effect438 import fixture, case, STAY, DAY, OB, RULE

NOTICE = "형을 선고하는 경우에는 재판장은 피고인에게 상소할 기간과 상소할 법원을 고지하여야 한다."
PAIR = "형을 선고하는 경우에 재판장은 상소법원뿐만 아니라 상소기간을 피고인에게 고지해야 한다."
WHY = "증거의 요지를 기재할 때 어느 증거의 어느 부분에 의하여 범죄사실을 인정하였냐 하는 이유까지 설명할 필요가 없고 어떤 증거에 의하여 어떤 범죄사실을 인정하였는가를 알 수 있을 정도로 증거의 중요 부분을 표시하면 된다."


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    assert len(run.ARMS) == len(set(run.ARMS)) == 16
    out = tmp_path / "review444"
    out.mkdir()
    run.persist(out / "lock444", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


def packet():
    q = Query(
        STAY.replace("있으나", "있지만,").replace(
            "제20조 제1항의 기각결정", "간이기각결정"
        ),
        DAY,
    )
    initial = dict(
        query=digest([q.text, "", q.day]),
        routes=dict(retrieved=0),
        candidates=3,
        methods=[],
        conclusion=None,
        stop="compound",
        evidence=digest([]),
    )
    app = dict(
        stop="compound",
        children=[0, 0],
        raw=digest([q.text, "", ""]),
        scene=Scene(q.text).audit(),
    )
    primary = dict(
        stop="review",
        paths=dict(primary=[], application=[]),
        detail=dict(initial=initial, application=app),
    )
    extra = dict(paths={}, detail=dict(blocked=[], missing=[]))
    r = fixture()
    proof = r.evaluate(q)[-1]
    return (
        r.idx,
        q,
        primary,
        extra,
        dict(state="UNKNOWN", review=True, proofs=[proof]),
        dict(stop="review"),
    )


@pytest.mark.parametrize(
    "change",
    [
        "child",
        "other",
        "scene",
        "missing",
        "blocked",
        "query",
        "proof",
        "context",
        "hold",
        "time",
        "detail",
        "extra",
    ],
)
def test_recheck_rejects_nonempty_or_changed_packet(change):
    idx, q, p, e, c, l = packet()
    assert eligibility(idx, q, p, e, c, l) == "complete_compound"
    if change == "child":
        p["detail"]["application"]["children"][0] = 1
    if change == "other":
        p["paths"]["application"].append(None)
    if change == "extra":
        e["paths"]["history"] = [None]
    if change == "scene":
        p["detail"]["application"]["scene"]["ambiguous"] = True
    if change in {"missing", "blocked"}:
        e["detail"][change] = ["history"]
    if change == "query":
        p["detail"]["initial"]["query"] = "other"
    if change == "proof":
        c["proofs"][0]["truth"] = False
    if change in {"context", "hold"}:
        q = replace(q, **{change: "별건"})
    if change == "time":
        q = replace(q, day="2011-01-01")
    if change == "detail":
        p["detail"]["other"] = True
    assert eligibility(idx, q, p, e, c, l) != "complete_compound"


@pytest.mark.parametrize("veto", [True, False])
def test_recheck_runs_full_resolution_again(veto):
    idx, q, p, e, c, l = packet()
    calls = []

    def decide(q, core, e):
        calls.append(core["stop"])
        if core["stop"]:
            return c, l
        if veto:
            return dict(c, state="CONFLICT"), dict(stop="conflict")
        return dict(c, state="TRUE", review=False), dict(stop="proved")

    check, log = reconsider(NS(registry=idx, arm="full"), q, p, e, decide)
    assert calls == ["review", ""] and p["stop"] == "review"
    assert check["state"] == ("UNKNOWN" if veto else "TRUE")
    assert log["clearance"] == ("secondary_veto" if veto else "complete_compound")


def history():
    idx = fixture().idx
    v = idx.laws["rules"][0]
    old = replace(
        v,
        day="2001-01-01",
        source="before",
        rows={"137.0": dict(text=RULE), "135.0": dict(text=OBJECTION)},
    )
    idx.laws["rules"].append(old)
    return idx


def test_movement_needs_two_phases_and_binds_raw_history():
    q = Query(OB, DAY)
    assert Reader(fixture().idx).evaluate(q)[0] == "cross_reference"
    idx = history()
    state, f, rows, p = Reader(idx).evaluate(q)
    assert state == "proved" and p["truth"]
    validate(q, p)
    assert "historical_reference" in rows[0][3]
    idx.laws["rules"].reverse()
    assert Reader(idx).evaluate(q)[-1] == p
    idx.laws["rules"][0].rows["135.0"]["text"] += " "
    with pytest.raises(ValueError, match="changed support"):
        prove(idx, q, f, rows)


@pytest.mark.parametrize(
    "change",
    [
        "tie",
        "duplicate",
        "partial",
        "reference",
        "replacement",
        "overlap",
        "future",
        "caution",
        "rollback",
        "twice",
    ],
)
def test_movement_veto(change):
    idx = history()
    v, old = idx.laws["rules"]
    if change == "tie":
        idx.laws["rules"].append(replace(old, source="other", rows={}))
    if change == "duplicate":
        v.rows["9.0"] = dict(text=OBJECTION)
    if change == "partial":
        idx.laws["rules"][1] = replace(old, partial=True)
    if change == "reference":
        old.rows["137.0"]["text"] += " 변경"
    if change == "replacement":
        v.rows["135.0"]["text"] = "다른 이의신청"
    if change == "overlap":
        old.rows["135-2.0"] = dict(text="다른 조문")
    if change == "future":
        idx.laws["rules"][0] = replace(v, day="2021-01-01")
    if change == "caution":
        old.rows["135.0"]["caution"] = True
    if change in ("rollback", "twice"):
        idx.laws["rules"].append(replace(old, day="2010-01-01"))
    if change == "twice":
        idx.laws["rules"].append(replace(v, day="2011-01-01"))
    state, _, rows, p = Reader(idx).evaluate(Query(OB, DAY))
    if change in ("future", "rollback"):
        assert state == "proved" and rows[0][3] == ("statutory",)
        assert all(u["day"] <= DAY for u in p["trace"])
    else:
        assert not p


def test_both_notice_objects_need_matching_roles_and_condition():
    idx = fixture(extra={"cpa.324.0": NOTICE}).idx
    for generic in (False, True):
        reader = Reader(idx, generic)
        q = Query(PAIR, DAY)
        state, f, rows, p = reader.evaluate(q)
        assert state == "proved" and len(p["derivation"]["trace"]) == 2
        validate(q, p)
        with pytest.raises(ValueError):
            prove(idx, q, f, rows[::-1])
        for alt in ("유죄판결을 선고", "구속"):
            assert (
                reader.evaluate(Query(PAIR.replace("형을 선고", alt), DAY))[0]
                == "different_condition"
            )
        for a, b in (
            ("피고인", "검사"),
            ("재판장", "법원"),
            ("고지", "통지"),
            ("뿐만 아니라", " 또는 "),
            ("상소기간", "상소법원"),
            ("해야", "할 수 있다고"),
            ("피고인에게", ""),
        ):
            assert not reader.evaluate(Query(PAIR.replace(a, b), DAY))[-1]
        assert (
            reader.evaluate(Query(PAIR.replace("상소기간", "공판기일"), DAY))[0]
            == "partial"
        )


def test_defense_keeps_the_antecedent_and_does_not_guess():
    t = "피고인이 범행현장부재(alibi)를 주장한 경우, 이에 대한 거증 책임은 피고인에게 있다."
    f = read(t)
    assert f.kind == "defense" and f.effects[0].query.startswith(
        "피고인이범행현장부재를주장한경우,범행현장부재"
    )
    assert not read(t.replace("범행현장부재", "정당방위 또는 범행현장부재"))
    assert not read(t.replace("피고인이", "검사가"))
    assert not Reader(fixture().idx).evaluate(Query(t, DAY))[-1]


def test_degree_rejects_incomplete_holding():
    s = "판결이유에서밝힐증거의요지는제목만표시하여서는안되나" + STANDARD + "만하면된다"
    d = case(s, "판결이유에 밝힐 증거요지의 설시정도.", "형사소송법 제323조")
    result, checks = Reader(fixture(d).idx).scan(Query(WHY, DAY))
    assert checks[1]["state"] == "restriction" and result[-1] is None
    assert read(WHY).effects[1].action == "sufficient"
    assert read(WHY.replace("하면 된다", "하여야 한다")).effects[1].action == "minimum"


def test_clearance_audit_checks_both_leaves(monkeypatch):
    from tools import gaps_review444 as gaps

    idx, q, _, _, c, _ = packet()
    monkeypatch.setattr(
        gaps, "projection_groups", lambda *_: [(None, [(0, "claim", q)])]
    )
    item = dict(
        group=0,
        claim="claim",
        pending=False,
        target=True,
        atoms=0,
        bound=0,
        reading=None,
        leaf_checks=[],
        review_recovered=True,
        prior="proved",
        state="unsupported",
    )
    check = dict(
        c, claim="claim", state="TRUE", query=q.key, review=False, stop="proved"
    )
    data = dict(
        year=2014,
        paper=digest([]),
        audit=[item],
        records=dict(full=[dict(checks=[check])]),
    )
    assert gaps.analyze([], data)["recovered_review"] == {"stay": 1}
    check["state"] = "FALSE"
    with pytest.raises(ValueError, match="changed clearance"):
        gaps.analyze([], data)
    check["state"] = "TRUE"
    check["proofs"][0]["derivation"]["trace"].popitem()
    with pytest.raises(ValueError):
        gaps.analyze([], data)


def test_sufficiency_needs_a_dated_chain_and_an_independent_explanation():
    note = (
        "판결이유에서밝힐증거의요지는제목만표시하여서는안되나" + STANDARD + "만하면된다"
    )
    d = case(note, "판결이유에 밝힐 증거요지의 설시정도.", "형사소송법 제323조")
    d["body"] = (
        '【이 유】\n그러나,유죄판결에서밝혀야될이유로서의"증거의요지"는필요한증거의제목만을표시하여서는안되나그렇다고어느증거의어느부분에의하여범죄사실을인정하였냐하는이유설명까지를할필요는없으며,다만'
        + STANDARD
        + "하면된다함이당원의판례(1.1.1.선고1형상1판결)이므로,원심이인용한제1심판결이유중증거의요지를보면그적시증거중판시사실에부합또는조응하는부분이라고명시하고있어증거설시로서부족함이있다고보기어렵고,거기에소론위법이없다.」논지는이유없다."
    )
    laws = {"cpa.323.1": "판결 이유에 증거의 요지를 표시하여야 한다."}
    (state, _, rows, p), _ = Reader(fixture(d, extra=laws).idx).scan(Query(WHY, DAY))
    assert state == "partial" and not p and rows[1][0] == "bound"
    earlier = dict(d, day="1998-01-01")
    _, checks = Reader(fixture(earlier, extra=laws).idx).scan(Query(WHY, DAY))
    assert checks[1]["state"] == "sufficiency_continuity"
