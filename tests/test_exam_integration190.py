import pytest
from law_rag.reasoning.joint_proofs import integrate
from law_rag.reasoning.exam_independent import truth
from law_rag.reasoning.joint_meaning import normalize
from law_rag.reasoning.joint_atoms import split, compose
from law_rag.reasoning.joint_relations import compare, Relations
from law_rag.reasoning.rebuttal_search import Passage
from types import SimpleNamespace


def check(value=None):
    return dict(
        claim="claim",
        label="A",
        state={True: "TRUE", False: "FALSE", None: "UNKNOWN"}[value],
        proofs=(
            []
            if value is None
            else [
                dict(
                    method="original",
                    ids=["law"],
                    hashes=["hash"],
                    trace=[dict(id="law")],
                    truth=value,
                )
            ]
        ),
    )


def test_187_duplicate_paths_and_veto():
    extra = dict(check(True)["proofs"][0], method="new")
    c = integrate(check(True), check(), [extra])
    assert truth(c) is True and len(c["proofs"]) == 1
    assert len(next(iter(c["derivations"].values()))) == 2
    clash = integrate(check(True), check(False), [extra])
    assert truth(clash) is None and clash["review"] and clash["state"] == "CONFLICT"
    held = integrate(dict(check(), review=True), check(True))
    assert held["review"] and truth(held) is None


def test_187_rejects_claim_substitution_or_incomplete_trace():
    with pytest.raises(ValueError):
        integrate(check(), dict(check(True), claim="neighbor"))
    with pytest.raises(ValueError):
        integrate(check(), dict(check(True), proofs=[]))
    c = check(True)
    c["proofs"][0]["trace"] = []
    with pytest.raises(ValueError):
        integrate(check(), c)


@pytest.mark.parametrize(
    "a,b",
    [
        ("검사는 서류를 제출하였다.", "서류가 검사에 의해 제출되었다."),
        ("검사는 서류를 제출할 수 있다.", "서류를 검사가 제출하는 것이 허용된다."),
        ("검사는 서류를 제출할 수 없다.", "검사는 서류의 제출이 금지된다."),
        ("검사는 서류를 제출하여야 한다.", "검사는 서류를 제출할 의무가 없는 것은 아니다."),
        ("법원은 검사로 하여금 서류를 제출하게 한다.", "법원은 검사에게 서류를 제출하도록 한다."),
        (
            "법원은 신청이 있는 경우에는 서류를 교부해야 한다.",
            "신청이 있는 경우에는 법원은 서류를 교부해야 한다.",
        ),
        ("재심의 청구는 효력이 없다.", "재심청구는 효력이 인정되지 않는다."),
    ],
)
def test_188_scoped_equivalence(a, b):
    assert normalize(a) and normalize(a) == normalize(b)


@pytest.mark.parametrize(
    "b",
    [
        "법원은 서류를 제출해야 한다.",
        "검사는 자료를 제출해야 한다.",
        "검사는 서류를 제출할 수 있다.",
        "검사는 즉시 서류를 제출해야 한다.",
        "검사는 서류를 제출하지 않을 수 있다.",
        "신청이 있는 경우에만 검사는 서류를 제출해야 한다.",
    ],
)
def test_188_no_role_object_or_force_loss(b):
    assert normalize("검사는 서류를 제출해야 한다.") != normalize(b)


def test_189_all_atoms_even_after_dispositive_result():
    s = "법원은 신청을 기각할 수 있으며, 검사는 서류를 제출해야 하고, 피고인은 기록을 열람할 수 없다."
    g = split(s)
    assert [a.text for a in g.parts] == [
        "법원은 신청을 기각할 수 있다",
        "검사는 서류를 제출해야 한다",
        "피고인은 기록을 열람할 수 없다.",
    ]
    yes, no = check(True)["proofs"], check(False)["proofs"]
    assert compose(s, g, [no, yes, []]) is None
    assert compose(s, g, [no, yes, yes + no]) is None
    assert compose(s, g, [no, yes, yes])["truth"] is False
    with pytest.raises(ValueError):
        compose(s, g, [no, yes])


def test_189_or_requires_each_side_and_proviso_stays_bound():
    s = "검사는 신청을 할 수 있다. 또는 법원은 신청을 기각할 수 있다."
    g = split(s)
    assert g.op == "or" and g.evaluate([True, None]) is None and g.evaluate([True, False])
    assert split(s.replace("또는", "다만,")).paired
    assert not split(s.replace("검사는", "동의가 있는 경우에는 검사는"))
    assert not split(s.replace("법원은", "그 경우에는"))


def search(*texts):
    units = {
        str(i): Passage(str(i), t, "src", "1", "2019-01-01", "statute", "bound")
        for i, t in enumerate(texts)
    }
    return Relations(SimpleNamespace(units=units, authorized=lambda k: True))


DUTY = "검사는 서류를 제출해야 한다."
MAY = "검사는 서류를 제출할 수 있다."
MUST_NOT = "검사는 서류를 제출할 수 없다."


def test_190_direction_and_gaps():
    assert compare(DUTY, MAY) == "entails"
    assert compare(MAY, DUTY) == "unsupported"
    assert compare(DUTY, MUST_NOT) == "contradicts"
    assert compare(DUTY, "법원은 서류를 제출해야 한다.") == "participant_gap"
    assert compare(DUTY, "동의가 있는 경우에는 " + DUTY) == "condition_gap"
    assert (
        compare("신청이 있는 경우에만 " + MAY, "신청이 있는 경우에만 " + MUST_NOT) == "unsupported"
    )
    assert (
        compare("법원은 예외적으로 서류를 제출할 수 있다.", "법원은 서류를 제출할 수 있다.")
        == "scope_gap"
    )


def test_190_candidate_hints_cannot_vote_or_hide_ambiguous_evidence():
    r = search(DUTY, MUST_NOT)
    assert not r.single("피고인은 신청할 수 있다.", ["1", "missing"])[0]
    paths, _ = r.single(MAY, ["1"] * 5)
    assert [p["truth"] for p in paths] == [True, False]


def test_190_standalone_atoms_must_all_be_supported():
    s = "검사는 서류를 제출할 수 없고 법원은 문서를 교부해야 한다."
    assert not search(DUTY).prove(s)[0]
    paths, _ = search(DUTY, "법원은 문서를 교부해야 한다.").prove(s)
    assert paths[0]["truth"] is False and len(paths[0]["atoms"]) == 2
    assert paths[0]["ids"] == ["0", "1"]


def test_190_proviso_keeps_both_spans_and_cannot_be_reused_alone():
    src = "검사는 서류를 제출할 수 있다. 다만, 법원은 문서를 교부할 수 없다."
    query = "검사는 서류를 제출할 수 있지만 법원은 문서를 교부할 수 없다."
    r = search(src)
    assert not r.prove(MAY)[0]
    p = r.prove(query)[0][0]
    assert p["paired"] and p["truth"] and len(p["atoms"]) == 2
    assert not r.prove(query.replace("법원은", "검사는"))[0]
    assert not r.prove(query.replace("없다", "있다"))[0]


def test_advisory_model_never_overrides_primary_evidence():
    from law_rag.reasoning.exam_live import digest

    r = search(DUTY)
    claim = "법원은 신청을 기각할 수 있다."
    hint = dict(claim=digest(claim), ids=["0"], truth=True, score=1)
    assert not r.suggested(claim, hint)[0]
    with pytest.raises(ValueError):
        r.suggested(MUST_NOT, hint)
    assert r.suggested(MUST_NOT, dict(hint, claim=digest(MUST_NOT)))[0][0]["truth"] is False


def test_omission_does_not_prove_contradiction():
    assert compare("동의가 있는 경우에는 " + DUTY, DUTY) == "condition_omitted"
    assert compare("특별한 사정이 없는 한 " + DUTY, DUTY) == "exception_omitted"
    assert not search("동의가 있는 경우에는 " + DUTY).single(DUTY, ["0"])[0]


def test_legacy_proof_cannot_short_circuit_compound():
    from tools.run_joint190 import combine_claim
    from law_rag.reasoning.exam_live import digest

    s = "검사는 서류를 제출할 수 없고 법원은 문서를 교부해야 한다."
    audit = dict(claim_id="claim", text_hash=digest(s), blocked=False, proposal=None, candidates=[])
    checks, _ = combine_claim(check(False), check(), audit, s, search(DUTY))
    assert truth(checks[0]) is False and truth(checks[-1]) is None
    assert checks[-1]["atom_hold"]
    with pytest.raises(ValueError):
        combine_claim(check(False), check(), audit, DUTY, search(DUTY))


def test_190_lock_precedes_grading(tmp_path, monkeypatch):
    from tools import score_joint190 as score

    def forbidden(*args):
        pytest.fail("premature scoring")

    monkeypatch.setattr(score, "key_marks", forbidden)
    lock = tmp_path / "fake"
    lock.write_text("{}", encoding="utf8")
    monkeypatch.setattr(score, "LOCK", lock)
    (tmp_path / "lock190").write_text('{"unregistered":true}', encoding="utf8")
    with pytest.raises(ValueError, match="unregistered"):
        score.score(tmp_path, tmp_path)


def test_190_review_and_unbound_model_input():
    from tools.run_joint190 import combine_claim
    from law_rag.reasoning.exam_live import digest

    audit = dict(
        claim_id="claim", text_hash=digest(DUTY), blocked=True, proposal=None, candidates=[]
    )
    checks, _ = combine_claim(check(), check(), audit, DUTY, search(DUTY))
    assert all(truth(c) is None for c in checks)
    with pytest.raises(ValueError):
        search(DUTY).suggested(DUTY, dict(claim=digest(DUTY), ids="model verdict"))


def test_190_private_snapshot_replacement_detected(tmp_path):
    from tools.restore_proofs187 import checked, digest

    p = tmp_path / "snapshot"
    p.write_text('{"proposition":"other"}')
    with pytest.raises(ValueError, match="changed evidence"):
        checked(p, digest({"proposition": "initial"}))


def test_190_duplicate_invariance():
    r = search(DUTY)
    a = r.prove(MAY)[0]
    b = r.prove(MAY, ["0", "missing", "0"])[0]
    assert a == b and len(a) == 1
    assert r.prove(MAY, exact=True)[0] == []


def test_190_attach_only_explicit_participant_and_listed_hearing():
    grant = "법원은 참여인을 지정하여 심문기일 및 준비기일 등 소송절차에 참여하게 할 수 있다."
    limit = "참여인은 기일에 의견을 진술할 수 있다. 다만, 기록을 복사할 수 없다."
    t = "참여인은 소송절차에 참여하여 준비기일에 의견을 진술할 수 있지만 기록을 복사할 수 없다."

    def run(grant, claim=t, edition="src"):
        units = {
            k: Passage(k, v, ed, "1", "2020-01-01", "statute", "verified")
            for k, v, ed in [("cpa.1.1", grant, edition), ("cpa.1.2", limit, "src")]
        }
        r = Relations(SimpleNamespace(units=units, authorized=lambda k: True))
        assert not r.prove(claim, exact=True)[0]
        return r.prove(claim)[0]

    p = run(grant)[0]
    assert len(p["atoms"]) == 2 and p["atoms"][0]["paths"][0]["ids"] == ["cpa.1.2", "cpa.1.1"]
    assert p["atoms"][1]["paths"][0]["ids"] == ["cpa.1.2"]
    assert not run(grant.replace("참여인", "다른사람"))
    assert not run(grant, t.replace("준비기일", "판결선고기일"))
    assert not run(grant, t.replace("없다", "있다"))
    assert not run(grant, edition="stale")


def test_190_published_replay_and_cohort_are_pinned():
    from tools.run_joint190 import LOCK, DATA, STAGES, read, code, digest

    lock = read(LOCK)
    report = read(DATA / "exam_joint190_scores.json")
    assert lock["code"] == code() and digest(lock) == report["lock"]
    assert set(lock["predictions"]) == set(report["years"]) == {"2019", "2020"}
    for stage in STAGES:
        stats = report["overall"][str(stage)]
        assert stats["questions"] == 40 and stats["claims"] == 159
        assert stats["confirmed"] == sum(
            year[str(stage)]["confirmed"] for year in report["years"].values()
        )
        assert stats["unresolved_per_question"].get("0", 0) >= stats["answered"]
    assert report["transitions"]["175-190"]["lost"] == 0
    assert report["transitions"]["175-190"]["reversed"] == 0
    c = lock["controls"]["controls"]
    assert c["alias"] == c["opposite"] == c["sources"] > 0
    assert c["both_located"] == c["pairs"] > 0 and c["partial_leak"] == c["role_leak"] == 0
