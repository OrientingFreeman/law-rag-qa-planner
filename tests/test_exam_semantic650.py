from law_rag.reasoning import semantic650 as s
from tools.measure650 import partitions, eligible


def test_split_and_blinding():
    d = dict(heading="법원이 증거를 조사할 수 있는지 여부(적극)", body="【이유】")
    assert eligible(d) == "법원이 증거를 조사할 수 있는지"
    assert (
        eligible(dict(d, heading="법원이 허가할지 여부(소극)와 신청 여부(적극)"))
        is None
    )
    a, b, c = partitions(
        [
            ("하나의 공통 쟁점이다", "a", "1"),
            ("하나의 공통 쟁점이다", "b", "2"),
            ("다른 질문", "b", "3"),
        ]
    )
    assert a == b == c


def test_source_boundary():
    body = "【주문】결론은 숨긴다. 【이 유】  기한 안에 제출한 경우 심리할 수 있다. 대법관 홍"
    (p,) = s.passages(body)
    assert p.verify(body).text.startswith("기한")
    assert s.vote(p.text) is True


def test_preserve_force_and_polarity():
    assert s.issue("신청할 수 있는지").family == "permission"
    assert s.issue("신청할 수 있는지").statement == "신청할 수 있다."
    assert s.issue("신청할 수 없는지").sign is False
    assert s.issue("신청해야 하는지").family == "duty"
    assert not s.issue("신청 관련 쟁점")


def test_retrieval_excludes_ownership_and_metadata():
    from tools.measure650 import bank_for

    owners, bank = bank_for([("질문", "【이유】 신청이 있으면 심리를 진행할 수 있다.")])
    assert owners == [0]
    assert set(vars(bank[0])) == {"start", "end", "text"}
    assert s.dice(set(), set()) == 0
