import pytest
from law_rag.reasoning.auto594 import Reader, canonical, propositions
from law_rag.reasoning.integrated274_core import Query

A = "검사는 기록을 확인할 수 있다"
B = "법원은 신청서를 재판부에 제출할 수 있다"
JOINT = A[:-1] + "고, " + B + "."
DAY = "2010-01-01"


def doc(text, k="a"):
    return dict(
        key=k, day=DAY, ref=k, body="【이 유】\n" + text, summary="", heading=""
    )


def test_joint_proves_only_explicit_independent_clauses():
    r = Reader([doc(JOINT)])
    assert len(propositions(JOINT)) == 3
    for t in (A, B):
        c, _ = r.decide(Query(t, DAY))
        assert c["state"] == "TRUE"
        proof = c["proofs"][0]
        assert proof["alignment"]["strategy"] == "conjunct"
        assert (
            proof["trace"][0]["span"][1] - proof["trace"][0]["span"][0]
            == len(JOINT) - 1
        )
    assert r.decide(Query(B.replace("있다", "없다"), DAY))[0]["state"] == "FALSE"


@pytest.mark.parametrize(
    "prefix",
    ["신청한 경우 ", "허가를 받아야 하는 때 ", "처분에 따라 ", "조건이 있으면 "],
)
def test_never_drop_an_antecedent(prefix):
    assert len(propositions(prefix + JOINT)) == 1
    assert Reader([doc(prefix + JOINT)]).decide(Query(B, DAY))[0]["state"] == "UNKNOWN"


def test_reference_alias_and_material_changes():
    s = "제일심 법원은 기록을 확인할 수 있다고 볼 것이다(당원 1999. 1. 2. 선고 98도123 판결 참조)."
    t = "제1심 법원은 기록을 확인할 수 있다."
    assert canonical(s) == canonical(t)
    reader = Reader([doc(s)])
    assert reader.decide(Query(t, DAY))[0]["state"] == "TRUE"
    for other in [
        t.replace("1", "2"),
        t.replace("할 수 있다", "해야 한다"),
        t.replace("법원", "검사"),
        t + " 단서가 있다.",
    ]:
        assert reader.decide(Query(other, DAY))[0]["state"] == "UNKNOWN"


def test_counter_query_outside_top_k():
    reader = Reader([doc(JOINT), doc(B.replace("있다", "없다") + ".", "b")])
    reader.rank = lambda q: ["a"]
    assert reader.decide(Query(B, DAY))[0]["state"] == "CONFLICT"
