import pytest
from law_rag.reasoning.exam_mutations import variants, probe, summarize
from law_rag.reasoning.exam_modality import predicate, topical
from law_rag.reasoning.exam_elements import elements
from law_rag.reasoning.exam_implications import Literal, Rule, implications, follows
from law_rag.reasoning.exam_contradictions import compare_rule, closed_actor
from types import SimpleNamespace
from dataclasses import replace
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_multisearch import MultiSearch, merge
from law_rag.reasoning.exam_adversarial import Adversarial, reverse_query
from law_rag.reasoning.exam_independent import verdict
from law_rag.reasoning.exam_scope_review import verify_span, registry, same_scope, match, Reviewed
from law_rag.reasoning.exam_analogies import surface
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.exam_authority_graph import AuthorityGraph, role_bindings, order_reference
from law_rag.reasoning.exam_modality import readings
from law_rag.reasoning.exam_generalization import remove_heading
from tools.run_generalization import freeze, ARMS, EXTRA, prior
from tools.score_generalization import validate_run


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


def graph(*units):
    e = bank(*units)
    return AuthorityGraph(SimpleNamespace(engine=e, units=e.sources), SimpleNamespace(items={}))


def test_previous_article_and_incorporation_graph_is_bounded():
    a = unit("법원은 허가할 수 있다.", "cpa.8.1", "8")
    b = unit("전항의 규정을 적용한다.", "cpa.8.2", "8")
    c = unit("제8조제2항을 준용한다.", "cpa.9.1", "9")
    d = unit("형법 제8조제1항에 따른다.", "cpa.10.0", "10")
    g = graph(a, b, c, d)
    assert [e.kind for e in g.expand([c.key])] == ["incorporation", "previous"]
    assert not g.expand([d.key])
    assert len(g.expand([c.key], depth=1)) == 1
    assert not graph(a, b, replace(c, source="other")).expand([c.key])
    with pytest.raises(ValueError):
        g.expand([a.key], depth=20)


def test_graph_does_not_invert_a_definition_or_synthesize_a_new_member():
    a = unit("본법에서 구속이라 함은 구인과 구금을 포함한다.", "cpa.69.0", "69")
    b = unit(
        "피고인을 소환함에는 소환장을, 구인 또는 구금함에는 구속영장을 발부하여야 한다.",
        "cpa.73.0",
        "73",
    )
    g = graph(a, b)
    assert g.prove("구속은 구인을 포함한다.", {a.key})[0]["truth"]
    assert not g.prove("구속은 체포를 포함한다.", {a.key})
    assert not g.prove("구인은 구속을 포함한다.", {a.key})
    t = "피고인을 구금하는 경우에는 구속영장을 발부해야 한다."
    assert len(g.prove(t, {a.key})[0]["ids"]) == 2
    assert not graph(b).prove(t, {b.key})
    assert not g.prove(t.replace("구금", "소환"), {a.key})


def test_two_independent_citations_are_required_for_order_name():
    u = unit(
        "검사는 제262조제2항제2호의 결정에 따라 공소를 제기한 때에는 이를 취소할 수 없다.",
        "cpa.264-2.0",
        "264-2",
    )
    a = unit("a", "p1.1", "2010도123", "재정신청")
    b = unit("b", "p2.1", "2011도123", "재정신청")

    def cert(u2):
        return Reviewed(u2, (u,), "법제262조제2항제2호의공소제기결정", "citation", ())

    rev = SimpleNamespace(asof=SimpleNamespace(units={u.key: u}), items={a.key: cert(a)})
    t = "재정신청에서 법원의 공소제기결정에 따라 공소가 제기된 경우 검사는 공소취소를 할 수 없다."
    assert not order_reference(rev, t, {a.key})
    rev.items[b.key] = cert(replace(b, ref=a.ref))
    assert not order_reference(rev, t, {a.key})
    rev.items[b.key] = cert(b)
    assert order_reference(rev, t, {a.key})["truth"]
    assert not order_reference(rev, t, set())
    assert not order_reference(rev, t.replace("법원의", "검사의"), {a.key})


def test_named_firm_and_client_must_stay_distinct():
    text = "이해가 상반되는 공동피고인 丙과 丁 중 丙이 F 법무법인을 변호인으로 선임하고 F 법무법인이 담당변호사로 G를 지정하였는데 법원이 G를 丁의 국선변호인으로 선정하였다면 이는 丁의 국선변호인의 조력을 받을 권리를 침해하는 것이다."
    assert role_bindings(text)[1]
    for wrong in ("F 법무법인이", "법원이 G", "이는 丁"):
        assert not role_bindings(
            text.replace(wrong, wrong.replace("F", "J").replace("G", "H").replace("丁", "丙"))
        )


def test_rewrites_must_not_delete_the_only_condition():
    variants = list(readings("법원이 신청이 있는 경우에만 허가하는 것이 허용된다."))
    assert variants and all("경우에만" in v for v in variants)
    assert not list(readings("피고인이 아닌 자가 자료를 제출한다."))


def test_matrix_header_requires_a_full_column_sequence():
    layout = SimpleNamespace(kind="matrix", labels=("ㄱ", "ㄴ", "ㄷ"))
    assert remove_heading("자료 ㄱ ㄴ ㄷ", layout) == "자료"
    assert remove_heading("자료 ㄱ ㄷ", layout) == "자료 ㄱ ㄷ"


def test_ablation_and_probe_outputs_are_part_of_the_precommit():
    for year in (2017, 2018):
        with pytest.raises(ValueError):
            prior.registered(year)
    votes = {a: 1 for a in ARMS + EXTRA}
    r = dict(records=[dict(arms=votes)], mutations={})
    lock = freeze(r)
    votes["without_chains_rules"] = None
    assert freeze(r)["predictions"] != lock["predictions"]
    votes["without_chains_rules"] = 1
    r["mutations"]["added"] = {}
    assert freeze(r)["result"] != lock["result"]
    with pytest.raises(ValueError):
        validate_run(dict(year=2019), "", r, lock)


def test_express_substitution_requires_complete_target_and_quoted_replacements():
    a = unit(
        "제82조, 제83조제2항의 규정은 검사 또는 사법경찰관이 피의자를 체포하는 경우에 이를 준용한다. 이 경우 “구속”은 이를 “체포”로, “구속영장”은 이를 “체포영장”으로 본다.",
        "cpa.200-6.0",
        "200-6",
    )
    b = unit("구속영장은 수통을 작성하여 사법경찰관리 수인에게 교부할 수 있다.", "cpa.82.1", "82")
    c = replace(b, key="cpa.83.1", ref="83")
    t = "검사 또는 사법경찰관이 피의자를 체포하는 경우에는 체포영장은 수통을 작성하여 사법경찰관리 수인에게 교부할 수 있다."
    assert graph(a, b).prove(t, {a.key})[0]["ids"] == [a.key, b.key]
    assert not graph(a, c).prove(t, {a.key})
    assert not graph(a, b).prove(t.partition("에는 ")[2], {a.key})
    assert not graph(replace(a, text=a.text + " 별도 절차를 거친다."), b).prove(t, {a.key})


def test_express_override_depends_on_named_article():
    a = unit(
        "제87조에도 불구하고 신청이 있는 경우에는 법원은 계약서를 송달해야 한다.", "cpa.88.1", "88"
    )
    b = unit("법원은 계약서를 송달할 의무가 없다.", "cpa.87.0", "87")
    assert graph(a, b).prove(a.text, {a.key})[0]["method"] == "express_override"
    assert not graph(a).prove(a.text, {a.key})
    assert not graph(a, b).prove(a.text.replace("신청이 있는 경우에는", ""), {a.key})


@pytest.mark.parametrize("year", (2019, 2020))
def test_published_generalization_links_to_frozen_predictions(year):
    lock = prior.read(prior.DATA / f"exam_generalization_lock_{year}.json")
    metrics = prior.read(prior.DATA / f"exam_generalization_metrics_{year}.json")
    control = prior.read(prior.DATA / f"exam_application_lock_{year}.json")
    assert lock["year"] == year == metrics["year"]
    assert metrics["role"] == "development_regression"
    assert digest(lock) == metrics["lock"]
    assert digest(metrics["mutations"]) == lock["mutations"]
    assert set(lock["predictions"]) == set(ARMS + EXTRA)
    assert lock["scope_registry"] == digest(registry())
    assert lock["identical131"] and lock["baseline131"] == control["result"]
    assert lock["predictions"]["stage131"] == control["predictions"]["integrated"]
    assert metrics["all"]["scores"]["integrated"]["questions"] == lock["questions"]
    for subset in ("all", "distinct"):
        section = metrics[subset]
        scores = section["scores"]
        for source in ("stage131", "without_review", "without_chains"):
            delta = section["changes"][source + "_to_integrated"]
            assert scores["integrated"]["correct"] - scores[source]["correct"] == len(
                delta["fixed"]
            ) - len(delta["lost"])
        counts = section["proof_transitions"]
        assert section["confirmed"] == sum(
            counts.get(k, 0) for k in ("retained", "reversed", "new")
        )
