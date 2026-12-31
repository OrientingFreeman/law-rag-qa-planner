import pytest
from law_rag.reasoning.meaning_audit import inspect_loss, summary, digest


def test_221_first_loss_is_per_proposition():
    t = "신청이 있는 경우 법원은 신청인에게 해당 문서를 송부할 수 있다."

    def check(text, raw):
        audit = dict(
            query=digest([text, ""]),
            result="unmatched",
            candidates=[dict(source="p", document="d")],
        )
        inv = {"p": [dict(source="p", link=dict(document="d"), raw=x) for x in raw]}
        return inspect_loss(text, "", audit, inv)

    assert check(t, [])["first"] == "unbound"
    assert check("법원은 신청인에게 문서를 송부해야 한다.", [t])["first"] == "single"
    assert check(t, ["전혀 다른 문장이다."])["first"] == "overlap"
    a = dict(claim="x", loss=check(t, [t, t]))
    assert summary([a])["pairs"] == 2 and summary([a])["first"] == {"comparison": 1}
    with pytest.raises(ValueError):
        summary([a, a])
    with pytest.raises(ValueError):
        inspect_loss(t, "", {"query": "other"}, {})
