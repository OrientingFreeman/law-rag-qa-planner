import pytest
from law_rag.reasoning.meaning612 import Reader, assess, compile_rule
from law_rag.reasoning.integrated274_core import Query

A = "검사가 신청한 경우"
B = "변호인이 동의한 경우"
E = " 법원은 기록을 열람할 수 있다."


def test_operators():
    both = compile_rule(A + " 및 " + B + E)
    one = compile_rule(A + E)
    assert assess(one, both) == "missing"
    assert assess(compile_rule(B + " 및 " + A + E), both) == "supported"
    assert assess(one, compile_rule(A + " 또는 " + B + E)) == "supported"
    assert assess(both, one) == "missing"
    assert assess(compile_rule(A + E.replace("있다", "없다")), one) == "refuted"
    assert (
        assess(compile_rule(A + E.replace("할 수 있다", "해야 한다")), one)
        == "unrelated"
    )


@pytest.mark.parametrize("s", ["에만", "에도", "가 아니면", "에 한하여"])
def test_not_sufficient(s):
    assert not compile_rule(A + s + E)


def test_proof_and_veto():
    def doc(k, txt):
        return dict(
            key=k,
            ref=k,
            heading="",
            summary="",
            day="2013-01-01",
            body="【이 유】\n" + txt,
        )

    q = Query(A + E, "2014-01-01")
    a = doc("a", A + " 또는 " + B + E)
    r = Reader([a])
    c, log = r.decide(q)
    assert log["requirements"]["operator"] == "single" and c["state"] == "TRUE"
    r.verify(q, c["proofs"][0])
    r = Reader([a, doc("b", A + E.replace("있다", "없다"))])
    r.rank = lambda q: ["a"]
    assert r.decide(q)[0]["state"] == "CONFLICT"
