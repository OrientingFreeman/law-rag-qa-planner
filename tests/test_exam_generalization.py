import pytest
from law_rag.reasoning.exam_mutations import variants, probe, summarize


def test_mutations_do_not_label_actor_or_quantity_swaps_as_false():
    text = "검사는 신청이 있는 경우에는 3일 이내에 구속영장을 청구할 수 있다."
    cases = {v.kind: v for v in variants(text)}
    assert cases["actor"].text.startswith("변호인은")
    assert cases["order"].text.startswith("신청이 있는 경우에는 검사는")
    assert cases["quantity"].expectation == cases["procedure"].expectation == "review"
    assert cases["paraphrase"].expectation == "same"
    assert cases["negation"].expectation == "opposite"
    out = summarize(probe(text, True, lambda t: None))
    assert out["absolute"]["abstained"] == 1
    with pytest.raises(ValueError):
        probe(text, 1, lambda s: False)


from law_rag.reasoning.exam_modality import predicate, topical


@pytest.mark.parametrize(
    "a,b,expected",
    [
        ("하여야 한다", "할 수 있다", True),
        ("할 수 있다", "해야 한다", None),
        ("할 수 없다", "하는 것은 허용되지 아니한다", True),
        ("할 의무가 없다", "하면 안 된다", None),
        ("해야 한다", "하지 않아도 된다", False),
        ("하지 않으면 안 된다", "해야 한다", True),
        ("할 수 있다", "할 수 없다", False),
    ],
)
def test_modal_direction(a, b, expected):
    p = "검사는 자료를 제출"
    assert predicate(p + a).compare(predicate(p + b)) is expected


def test_preserve_scope_in_normalization():
    assert (
        predicate("법원은 허가할 수 없다.").compare(predicate("법원은 원칙적으로 허가할 수 없다."))
        is None
    )
    assert topical("검사가 통지해야 한다.") == topical("검사는 통지해야 한다.")
    assert topical("검사가 통지한 경우에는 허용된다.") != topical(
        "검사는 통지한 경우에는 허용된다."
    )
    assert predicate("법원은 허가할 수 있다.").reverse() == predicate("법원은 허가할 수 없다.").key


from law_rag.reasoning.exam_elements import elements


def test_requirements_have_distinct_witnesses_and_missing_slots():
    a = elements(
        "검사가 신청한 경우에는 동의가 없는 때에는 법원은 피고인에게 7일 이내에 자료를 송달해야 한다. 다만, 이의가 있는 경우에는 예외로 한다."
    )
    b = elements("법원은 5일 이내에 자료를 송달해야 한다.")
    assert a.negative and a.positive and a.exceptions
    assert "피고인" in a.objects and "피고인" not in a.actors
    assert a.differences(b)["negative"] == "missing"
    assert a.differences(b)["quantities"] == "changed"
    assert b.differences(a)["exceptions"] == "added"
    assert a.fingerprint() != b.fingerprint()


def test_article_and_procedure_do_not_disappear():
    a = elements("법원은 제10조의2 제3항에 따라 항소심에서 즉시 결정해야 한다.")
    assert a.references == ("제10조의2제3항",) and a.mode == "의무"
    assert "항소심" in a.procedure and "즉시" in a.timing


from law_rag.reasoning.exam_implications import Literal, Rule, implications, follows


def test_necessity_does_not_license_the_converse():
    s = "신청이 있는 경우에만 법원은 통지할 수 있다."
    t = s.replace("에만", "에는")
    assert follows(s, s) and not follows(s, t) and not follows(t, s)
    a, b, c = map(Literal, "abc")
    law = Rule(frozenset([a, b]), frozenset([c]))
    assert law.entails(law.contrapositive())
    assert law.apply({a}) is None and law.apply({a, b}) == c
    assert law.contrapositive().apply({c.opposite()}) is None
    assert law.contrapositive().apply({c.opposite(), a}) == b.opposite()
    assert law.apply({a, a.opposite(), b}) is None


def test_guard_connectives_and_unresolved_scope():
    s = "신청이 있는 경우 또는 동의가 있는 경우에는 법원은 통지할 수 있다."
    t = "동의가 있는 경우에는 법원은 통지할 수 있다."
    assert follows(s, t) and not follows(t, s)
    assert not follows(s.replace("또는", "그리고"), t)
    assert follows(t, s.replace("또는", "그리고"))
    assert not implications(s.replace("동의가 ", ""))
    assert not implications(s + " 다만, 예외로 한다.")
    assert not implications(t.replace("있는 경우", "있는 경우 또는 동의가 없는 경우"))


from law_rag.reasoning.exam_contradictions import compare_rule, closed_actor


def test_unsupported_substitutions_never_refute_a_claim():
    s = "검사는 7일 이내에 서류를 제출해야 한다."
    for t in (
        "법원은 7일 이내에 서류를 제출해야 한다.",
        "검사는 6일 이내에 서류를 제출해야 한다.",
        "검사는 항상 7일 이내에 서류를 제출해야 한다.",
    ):
        assert compare_rule(s, t) is None
    assert compare_rule(s, s.replace("해야 한다", "할 의무가 없다"))[1] is False


def test_fixed_quantities_and_closed_capacity():
    s = "항소제기기간은 7일로 한다."
    assert compare_rule(s, "항소제기기간은 8일이다.")[1] is False
    assert compare_rule(s, "항소제기기간은 7일 이하이다.")[1]
    assert compare_rule(s, "항소제기기간은 7시간이다.") is None
    a = "그 신청은 검사에 한하여 취소할 수 있다."
    b = "그 신청은 변호인이 취소할 수 있다."
    assert closed_actor(a, b)[1] is False
    assert closed_actor(a.replace("에 한하여", "가"), b) is None


from types import SimpleNamespace
from dataclasses import replace
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_multisearch import MultiSearch, merge


def unit(text, key="cpa.888.1", ref="888", title=""):
    return Unit(key, ref, title, text, "l1", "2018-01-01", "new")


def bank(*units):
    return SimpleNamespace(day="2019-01-01", sources={u.key: u for u in units}, changed={"폐기"})


def test_query_views_filter_before_ranking():
    a = unit("검사는 동의가 있는 경우에는 자료를 제출해야 한다.")
    idx = MultiSearch(
        bank(a, replace(a, key="b", day="2021-01-01"), replace(a, key="c", ref="폐기"))
    )
    paths = idx.channels("제888조에 따라 검사는 동의가 있는 경우에는 자료를 제출해야 한다.")
    assert "reference" in paths and "guard" in paths and "effect" in paths
    assert [r["id"] for r in idx.search(a.text)] == [a.key]
    assert merge(dict(x=["a", "a", "b"], y=["b"]), 1) == [dict(id="b", channels=["x", "y"])]


from law_rag.reasoning.exam_adversarial import Adversarial, reverse_query
from law_rag.reasoning.exam_independent import verdict


def test_direct_conflict_survives_top_k_and_discovery_stays_untrusted():
    a = unit("검사는 자료를 제출할 수 있다.")
    b = unit("검사는 자료를 제출할 수 없다.", "cpa.890.0", "890")
    e = bank(a, b)
    runner = Adversarial(MultiSearch(e), e.sources)
    hits = runner.search(a.text)
    assert verdict(runner.prove(a.text, hits)) == "CONFLICT"
    assert verdict(Adversarial(MultiSearch(e), {}).prove(a.text, hits)) == "UNKNOWN"
    assert reverse_query(a.text) == predicate(b.text).key
    assert not runner.prove("검사는 자료를 열람할 수 있다.", hits)


def test_proviso_requires_explicit_relevant_guard():
    a = unit("법원은 결정을 통지해야 한다. 다만, 신청이 있는 때에는 그러하지 아니하다.")
    e = bank(a)
    runner = Adversarial(MultiSearch(e), e.sources)
    t = "신청이 있는 경우에는 법원은 결정을 통지해야 한다."
    hits = runner.search(t)
    assert "exception" in hits[0]["channels"]
    assert verdict(runner.prove(t, hits)) == "FALSE"
    assert not runner.prove("법원은 결정을 통지해야 한다.", hits)


from law_rag.reasoning.exam_scope_review import verify_span, registry, same_scope, match, Reviewed
from law_rag.reasoning.exam_analogies import surface
from law_rag.reasoning.exam_live import digest


def test_individual_excerpts_cannot_promote_discovery_or_ignore_a_law_change():
    law = unit("법원은 기록을 검토해야 한다.")
    u = replace(
        unit("검사는 조사한 경우에는 법원에 통지해야 한다.", "p99998.2", "2017도123"),
        source="p99998",
        status="discovery",
    )
    e = bank(u, law)
    a = SimpleNamespace(units={law.key: law}, engine=e)
    excerpt = surface(u.text)
    meta = dict(
        status=u.status,
        source=digest([u.source, u.ref, u.day, u.title, u.text]),
        docket=u.ref,
        day=u.day,
        ranges=[[0, len(excerpt)]],
        span=digest(excerpt),
        anchors=[law.key],
        laws={law.key: digest(surface(law.text))},
        kind="standalone",
    )
    assert all("answer" not in row and "question" not in row for row in registry().values())
    item = verify_span(u, meta, a)
    assert match(item, u.text) is True
    assert match(item, "검사는 법원에 통지해야 한다.") is None
    assert not verify_span(u, dict(meta, ranges=[[0, 3]]), a)
    assert not verify_span(replace(u, title="다른 사건"), meta, a)
    assert not verify_span(u, dict(meta, anchors=[]), a)
    e.changed.add(u.ref)
    assert not verify_span(u, meta, a)
    e.changed.clear()
    a.units[law.key] = replace(law, text="다른 내용")
    assert not verify_span(u, meta, a)


def test_material_differences_and_modality():
    s = "피고인이 출석한 경우에는 검사는 서류를 제출할 수 있다."
    for alt in (
        s.replace("출석", "퇴정"),
        s.replace("검사", "변호인"),
        s.replace("경우에는", "경우에만"),
        s.replace("출석한", "출석하지 않은"),
        "언제나 " + s,
    ):
        assert same_scope(s, alt) is None
    assert same_scope(s, s.replace("할 수 있다", "할 수 없다")) is False
    assert same_scope(s, s.replace("할 수 있다", "해야 한다")) is None


def test_quoted_statute_must_be_the_bound_text():
    a = unit("법원은 기록을 검토해야 한다.")
    item = Reviewed(unit(""), (a,), "법원이심사하는경우에는적용되지않는다", "scope", ())
    claim = "“법원은 기록을 검토해야 한다.”라는 「형사소송법」 규정은 법원이 심사하는 경우에는 적용되지 않는다."
    item = replace(item, unit=replace(item.unit, title="형사소송법 제888조의 적용범위"))
    assert match(item, claim)
    assert match(item, claim.replace("검토해야", "송달해야")) is None
