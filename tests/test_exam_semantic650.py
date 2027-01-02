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
    assert set(vars(bank[0])) == {"start", "end", "text", "document"}
    assert s.dice(set(), set()) == 0


def test_roles_are_not_bags_of_words():
    def features(agent, obj):
        return s.roles(
            [
                (word, tag, 0, 1)
                for word, tag in [
                    (agent, "NNG"),
                    ("가", "JKS"),
                    (obj, "NNG"),
                    ("를", "JKO"),
                    ("신문", "NNG"),
                    ("하", "XSV"),
                ]
            ]
        )

    x = features("검사", "피고인")
    y = features("피고인", "검사")
    assert x.agents == {"검사"} and x.objects == {"피고인"} and x.actions == {"신문"}
    assert s.role_score(x, y) < s.role_score(x, x)


def test_effect_relation_not_last_negation():
    assert s.polarity("membership", "요건에 해당한다고 볼 수 없다.") is False
    assert (
        s.polarity("permission", "그 신청을 할 수 있다는 소론은 받아들일 수 없다.")
        is None
    )
    assert s.polarity("permission", "해당하면 신청할 수 있다.") is True
    assert s.polarity("duty", "해당하면 신청할 수 있다.") is None
    assert s.polarity("membership", "사유에 해당하지 않는다.") is False


def test_model_cannot_supply_missing_rule():
    assert s.agree(None, True) is None
    assert s.rating({"label": "neutral"}) is None
    assert s.rating({"hold": "length"}) is None
    assert s.rating({"label": "contradiction"}) is False
    p = s.Proposal(s.Span(0, 1, "가"), False, "permission", 0.3)
    assert s.agree(p, False) is False
    assert s.agree(p, True) is None
    assert s.agree(p, None) is None


def test_same_evidence_for_comparison_and_tie_veto():
    q = "검사가 신청할 수 있는지"
    a = "검사가 신청할 수 있다."
    b = "검사가 신청할 수 없다."
    first = s.Span(0, len(a), a)
    second = s.Span(0, len(b), b)
    jobs = s.nli_jobs(q, [(first, 0.9)])
    assert jobs["top"] == jobs["typed"] == (a, "검사가 신청할 수 있다.")
    assert s.propose(q, [(first, 0.9), (second, 0.9)]) is None
    assert s.propose(q, [(second, 0.9), (first, 0.9)]) is None
    assert s.nli_jobs("모호한 문장", [(first, 0.9)]) == {}


def test_span_and_effect_replay_veto():
    from types import SimpleNamespace
    from dataclasses import replace

    q = "검사가 법원에 신청할 수 있는지"
    body = "【이유】 검사가 법원에 신청할 수 있다. 다만 예외가 있다."
    p = s.propose(q, [(next(s.passages(body)), 1)])
    morph = SimpleNamespace(words=lambda t: set(t.split()), features=lambda t: [])
    flags = s.checks(q, p, body, morph)
    assert not flags["exception"]
    assert not s.checks(q.replace("검사", "증인"), p, body, morph)["parties"]
    import pytest

    with pytest.raises(ValueError):
        s.checks(q, replace(p, value=False), body, morph)
    with pytest.raises(ValueError):
        s.checks(q, p, " " + body, morph)


def test_logic_cannot_replace_a_missing_proof():
    from types import SimpleNamespace

    morph = SimpleNamespace(
        words=lambda t: {"신청", "검사", "법원"}, features=lambda t: []
    )
    q = "검사가 신청한 경우 법원은 심리할 수 있는지"
    b = "【이유】 검사가 신청한 경우 법원은 심리할 수 있다."

    def evaluate(body):
        return s.integrate(q, body, [(p, 1.0) for p in s.passages(body)], morph)

    assert evaluate(b) == (True, True)
    assert evaluate(b.replace("신청한", "서면으로 신청한")) == (True, None)
    assert evaluate(b + " 검사가 신청한 경우 법원은 심리할 수 없다.") == (None, None)
    assert evaluate(b.replace("검사", "증인")) == (None, None)


def test_model_consensus_does_not_open_exam():
    from tools.measure650 import eligible_for_exam

    assert not eligible_for_exam(
        {"proof": {"correct": 0, "incorrect": 0}, "off_proof": 0}
    )
    assert not eligible_for_exam(
        {"proof": {"correct": 3, "incorrect": 1}, "off_proof": 0}
    )
    assert not eligible_for_exam(
        {"proof": {"correct": 3, "incorrect": 0}, "off_proof": 1}
    )


def test_identical_fragment_in_other_body_is_not_same_evidence():
    import pytest

    t = "【이유】 검사가 신청할 수 있다."
    (p,) = s.passages(t)
    with pytest.raises(ValueError):
        p.verify(t + " 다음 문장이다.")


def test_similar_headings_stay_together_and_controls_are_separate():
    groups = partitions(
        [
            ("제1심에서 검사의 항고가 허용되는지", "case1", "A"),
            ("제1심에서 검사의 항고가 허용되는지에 관하여", "case2", "B"),
            ("형벌과 절차의 관계", "case2", "C"),
        ]
    )
    assert len(set(groups)) == 1
    from tools.measure650 import pools

    items = [
        ("가", "【이유】 신청이 있는 경우 법원은 허가할 수 있다."),
        ("나", "【이유】 신청이 없는 경우 법원은 허가할 수 없다."),
    ]

    class Scores:
        def __getitem__(self, index):
            return float(index[0] == index[1])

    for q, body, own, other in pools(items, Scores()):
        assert own[0][0].document == s.digest(body)
        assert other[0][0].document != s.digest(body)


def test_number_and_period_do_not_disconnect_upstream_rule():
    import pytest
    from types import SimpleNamespace
    from tools.measure650 import eligible_spans

    t = "【이유】 1. 검사가 법원에 신청할 수 있다."
    r = SimpleNamespace(start=t.index("검사"), text="검사가 법원에 신청할 수 있다")
    assert len(eligible_spans(t, [r])) == 1
    r.text = "검사가 법원에 신청"
    assert not eligible_spans(t, [r])
    with pytest.raises(ValueError):
        eligible_spans(" " + t, [r])
    assert s.issue("신청할 수 없다.").sign is False


def test_registered_results_and_gate():
    import json
    from tools.direct_exam_probe import DATA
    from tools.measure650 import eligible_for_exam

    d = json.loads((DATA / "exam_semantic650.json").read_bytes())
    for split, n in (("development", 190), ("validation", 65)):
        report = d[split]
        assert report["n"] == sum(report["families"].values()) == n
        assert not eligible_for_exam(report["integration"])
        for metric in report["retrieval"].values():
            assert metric["top1"] <= metric["top5"] <= n
        for x in (
            report["relation"],
            report["nli"]["top"],
            report["integration"]["proof"],
        ):
            assert x["correct"] + x["incorrect"] + x["abstained"] == n
    assert d["development"]["retrieval"]["char_idf"]["top1"] == 148
    assert d["validation"]["integration"]["off_source"] == 1


def test_exam_is_separate_and_evidence_was_used():
    import json
    from tools.direct_exam_probe import DATA

    report = json.loads((DATA / "exam_semantic650.json").read_bytes())["exam"]
    assert set(report["stats"]) == {"2014", "2019", "2020"}
    assert sum(x["nli_input"] for x in report["stats"].values()) == 221
    for arm, years in report["scores"].items():
        assert sum(sum(x.values()) for x in years.values()) == 243
        if arm == "proof":
            assert sum(x["abstained"] for x in years.values()) == 243
    assert sum(x["correct"] for x in report["scores"]["model"].values()) == 17
    assert sum(x["incorrect"] for x in report["scores"]["model"].values()) == 4
