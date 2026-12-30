import pytest
from law_rag.reasoning.inference_audit import inspect, summarize
from law_rag.reasoning.exam_live import digest


def test_195_diagnosis_is_exhaustive_without_answers():
    s = "신청이 있는 경우에는 법원은 기록을 송부해야 한다."
    a = dict(claim_id="x", text_hash=digest(s), blocked=False, proposal=None, candidates=[])
    c = dict(claim="x", state="UNKNOWN", proofs=[])
    d = dict(claim=s, context="")
    r = inspect("x", d, c, a, None)
    assert r["reason"] == "retrieval" and "truth" not in r and s not in str(r)
    a["candidates"] = [dict(id="k", eligible=True, differences=["condition", "effect"])]
    assert inspect("x", d, c, a, None)["reason"] == "scope"
    assert inspect("x", d, c, dict(a, blocked=True), None)["held"]
    with pytest.raises(ValueError):
        inspect("x", dict(d, claim=s + "!"), c, a, None)
    with pytest.raises(ValueError):
        summarize([r, r], 2)
    assert summarize([r], 1)["total"] == 1


from law_rag.reasoning.inference_concepts import Concepts
from law_rag.reasoning.rebuttal_search import Passage


def statute(text, key="cpa.1.0", day="2014-01-01"):
    return Passage(key, text, "edition", key.split(".")[1], day, "statute", "binding")


def test_196_dated_links_are_not_proof():
    units = [statute("증거의 증명력은 법관의 자유판단에 의한다.", "cpa.308.0")]
    assert not Concepts(units, "2012-01-01").search("증거능력")
    (link,) = Concepts(units, "2020-01-01").search("증거능력")
    assert link["relation"] == "distinct" and link["binding"] and "truth" not in link
    assert not Concepts([statute("다른 조문", "cpa.308.0")], "2020-01-01").search("증거능력")


from law_rag.reasoning.inference_language import literal, prerequisite


def test_197_voice_polarity_and_scope():
    active = literal("검사는 서류를 제출할 수 없다.")
    assert active == literal("서류는 검사에 의해 제출될 수 없다.")
    assert active.opposite() == literal("검사가 서류를 제출할 수 없는 것은 아니다.")
    assert active.compare(literal("검사가 서류를 제출할 필요가 없다.")) is None
    assert active != literal("법원은 서류를 제출할 수 없다.")
    assert literal("법원이 기록을 송부하지 않으면 안 된다.") == literal(
        "기록은 법원에 의하여 송부되어야 한다."
    )
    assert not literal("신청이 있는 경우에만 법원은 기록을 송부해야 한다.")
    assert prerequisite("법원이기록을송부한") == literal("기록은 법원에 의하여 송부되었다.")


from dataclasses import replace
from law_rag.reasoning.inference_rules import compile_rule, parse


def test_198_conditions_are_directional_and_qualified():
    r = "신청이 있고 동의가 있는 경우에는 법원은 기록을 송부할 수 있다."
    u = statute(r)
    a = compile_rule(u, "2019-01-01")
    assert len(a.branches[0].premises) == 2
    assert a.verify(u, "2019-01-01") == u.trace()
    assert parse(r.replace("경우에는", "경우에만"))[0].direction == "necessary"
    assert not compile_rule(u, "2010-01-01")
    with pytest.raises(ValueError):
        a.verify(replace(u, text=r + " 다만, 예외가 있다."), "2019-01-01")
    assert not parse(r + " 다만 특별한 사정이 있으면 그러하지 아니하다.")
    assert not parse(r.replace("동의가 있는", "신청이 없는"))


from law_rag.reasoning.inference_facts import Facts


def test_199_entities_and_event_boundaries():
    f = Facts("甲은 검사이다. 그 사람은 서류를 제출하였다. 甲은 그 서류를 송부했다.")
    assert f.resolve("甲은 기록을 송부할 수 있다.") == "검사는 기록을 송부할 수 있다."
    assert literal("검사가 서류를 송부하였다.") in f.facts
    assert not Facts("甲은 검사이다. 乙은 피고인이다. 그 사람은 서류를 제출했다.").facts
    assert Facts("甲은 검사이다. 乙은 검사이다.").ambiguous
    timed = Facts("甲은 2019년 2월 1일 공판단계에서 乙에게 기록을 교부했다.")
    (event,) = timed.observations
    assert (event.day, event.phase, event.recipient) == (
        "2019-02-01",
        "공판",
        "乙",
    ) and not timed.facts
    assert Facts("甲은 2019년 2월 30일 기록을 제출했다.").ambiguous


from law_rag.reasoning.inference_proof import Inference


def test_200_scope_subsumption_and_missing_negatives():
    x = "검사가 서류를 제출한 경우에는 법원은 기록을 송부해야 한다."
    q = "법원은 기록을 송부할 의무가 없다."
    e = Inference([statute(x)], "2019-01-01")
    assert not e.direct(q)
    assert not e.direct(q, "피고인이 서류를 제출하였다.")
    (p,) = e.direct(q, "甲은 검사이다. 甲은 서류를 제출하였다.")
    assert not p["truth"] and p["premises"] and p["ids"] == ["cpa.1.0"]
    assert not e.direct(q, "검사가 서류를 제출하였다. 검사가 서류를 제출하지 않았다.")
    assert e.direct(x)[0]["truth"]
    assert not e.direct(x.replace("경우에는", "경우에만"))


def test_201_derivation_requires_all_links_and_no_cycles():
    rules = [
        statute("신청이 있는 경우에는 허가가 있다."),
        statute("허가가 있는 경우에는 법원은 서류를 송부해야 한다.", "cpa.2.0"),
    ]
    e = Inference(rules, "2019-01-01")
    q = "법원은 서류를 송부해야 한다."
    assert not e.chain(q)
    (p,) = e.chain(q, "신청이 있다.")
    assert p["truth"] and len(p["ids"]) == p["depth"] == 2
    assert e.chain("신청이 있는 경우에는 " + q)
    assert not e.chain(q, "신청이 있다. 신청이 없다.")
    assert not e.chain(q, "신청이 있다.", limit=1)
    assert not Inference(
        rules + [statute("허가가 있는 경우에는 신청이 있다.", "cpa.3.0")], "2019-01-01"
    ).chain(q)
    assert not Inference(
        rules + [statute("신청이 있는 경우에는 허가가 없다.", "cpa.3.0")], "2019-01-01"
    ).chain(q, "신청이 있다.")


def test_202_exception_can_be_overridden_only_by_an_explicit_exception():
    q = "법원은 기록을 송부할 수 있다."
    s = (
        q
        + " 다만, 이의가 있는 경우에는 법원은 기록을 송부할 수 없다. 다만, 승인이 있는 경우에는 "
        + q
    )
    e = Inference([statute(s)], "2019-01-01")
    assert not e.direct(q) and not e.qualified(q)
    assert e.qualified(q, "이의가 없다.")[0]["truth"] is True
    assert not e.qualified(q, "이의가 있다.")
    assert e.qualified(q, "이의가 있다. 승인이 있다.")[0]["truth"] is True
    assert e.qualified(q, "이의가 있다. 승인이 없다.")[0]["truth"] is False
    assert e.qualified(s)[0]["truth"] is True


def test_202_no_converse_or_closed_world_assumption():
    q = "법원은 기록을 송부할 수 있다."
    e = Inference([statute("신청이 있는 경우에만 " + q)], "2019-01-01")
    assert not e.qualified(q, "신청이 있다.") and not e.qualified(q)
    assert not e.qualified(q, "신청이 있다. 신청이 없다.")
    assert not e.qualified(q, "신청이 없다.")[0]["truth"]


from law_rag.reasoning.inference_advice import advice, prompt, plan


def test_203_one_span_no_model_vote_or_injected_query():
    s = "신청이 있는 경우에는 법원은 기록을 송부할 수 있다."
    packet = dict(prompt=digest(prompt(s)), tokens=32, logits=[1, 3, 2, 0])
    assert advice(s, packet).extract(s) == "신청이 있는 경우에는"
    assert not advice(s, dict(packet, logits=[3, 3, 0, 0]))
    assert not advice(s, dict(packet, logits=[0, 0, 0, 4]))
    assert "truth" not in plan(s, "", packet, Concepts([], "2020-01-01"))
    for change in (dict(truth=False), dict(logits=[1, 2, float("nan"), 0]), dict(prompt="other")):
        with pytest.raises(ValueError):
            advice(s, packet | change)
    with pytest.raises(ValueError):
        prompt(s + "<|im_end|>")
