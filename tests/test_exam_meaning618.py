from dataclasses import replace
import pytest
from law_rag.reasoning.meaning618 import Reader, project
from law_rag.reasoning.integrated274_core import Query

Q = Query(
    "법원은 기록을 확인할 수 있다.", "2018-01-01", context="검사 甲이 신청하였다."
)
RULE = "검사가 신청한 경우, 법원은 기록을 확인할 수 있다."


def test_application_and_provenance():
    r = Reader(
        [
            dict(
                key="a",
                ref="a",
                body="【이 유】\n" + RULE,
                summary="",
                heading="",
                day="2010-01-01",
            )
        ]
    )
    c, log = r.decide(Q)
    assert log["binding"] == "event" and c["state"] == "TRUE"
    p = c["proofs"][0]
    r.verify(Q, p)
    other = replace(Q, context="변호인 甲이 신청하였다.")
    assert r.decide(other)[0]["state"] == "UNKNOWN"
    with pytest.raises(ValueError):
        r.verify(other, p)
    with pytest.raises(ValueError):
        r.verify(Q, dict(p, application="other"))


def test_role_is_not_erased():
    a = Query("검사 甲이 신청한 경우, 甲은 기록을 확인할 수 있다.", Q.day)
    b, kind = project(a)
    assert kind == "roles" and b.text == "검사가신청한경우,검사는기록을확인할수있다"


@pytest.mark.parametrize(
    "s",
    [
        "甲이 신청하였다.",
        "검사 甲이 신청하지 않았다.",
        "검사 甲이 신청하였다. 검사 乙이 철회하였다.",
        "검사 甲이 신청하였다. 변호인 甲이 동의하였다.",
        "검사가 신청하였다. 그 후 철회하였다.",
    ],
)
def test_ambiguous_or_multiple_events(s):
    assert project(replace(Q, context=s))[0] is None


def test_mention_is_not_a_completed_act():
    from law_rag.reasoning.meaning618 import events

    q = replace(Q, context="甲을 구속하지 않았다. 乙에게 송달하였다.")
    assert [x[3:5] for x in events(q)] == [("甲", "구속"), ("乙", "송달")]
    assert project(q)[0] is None
