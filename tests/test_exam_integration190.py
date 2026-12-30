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
