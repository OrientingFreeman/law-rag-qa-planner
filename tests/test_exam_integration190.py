import pytest
from law_rag.reasoning.joint_proofs import integrate
from law_rag.reasoning.exam_independent import truth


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


from law_rag.reasoning.joint_meaning import normalize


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


from law_rag.reasoning.joint_atoms import split, compose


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
