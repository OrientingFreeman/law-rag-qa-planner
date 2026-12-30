from dataclasses import replace
from types import SimpleNamespace
import pytest
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_doctrine import parts, extract_unit, reasons
import sqlite3
from law_rag.reasoning.exam_doctrine_index import Doctrines
from law_rag.reasoning.exam_lineage import Lineage
from law_rag.reasoning.exam_commentary import Commentary, requested, assess
from law_rag.reasoning.exam_readings import reading
from law_rag.reasoning.exam_refutation import assess as refute
from law_rag.reasoning.exam_history import History
from law_rag.reasoning.exam_cascade import expand, grounded
from law_rag.reasoning.exam_opinion_links import opinion_rows, resolve, OpinionLinks
from law_rag.reasoning.exam_synthesis import definition, Synthesis
from tools.run_synthesis import freeze, ARMS148, prior, export
from tools.score_synthesis import validate_run


def case(text, k="p1.1", day="2018-01-01"):
    return Unit(k, "17도13", "제출 가능 여부", text, k.split(".")[0], day, "precedent_review")


def law(text, key="cpa.1.1"):
    return Unit(key, key.split(".")[1], "기록", text, "l12", "2017-01-01", "new")


def context(*units):
    sources = {u.key: u for u in units}
    return SimpleNamespace(
        engine=SimpleNamespace(sources=sources, day="2020-01-01", changed=set()),
        units={u.key: u for u in units if not u.case},
    )


def test_located_principle_and_facts():
    u = case(
        "형사소송법 제12조에 따라 신청이 있는 때에는 법원은 기록을 교부해야 한다. 이 사건에서 원심은 기각하였다."
    )
    t, a, b = extract_unit(u)
    assert (t.kind, a.kind, b.kind) == ("issue", "principle", "application")
    assert a.laws == (("12", ""),) and a.condition and a.resolve(u).endswith("한다.")
    with pytest.raises(ValueError):
        a.resolve(replace(u, text=u.text + "단서"))
    with pytest.raises(ValueError):
        replace(a, start=3).resolve(u)


def test_exception_cannot_be_detached():
    u = case("검사는 사건기록을 보존해야 한다. 다만 특별한 사정이 있는 경우에는 그러하지 아니하다.")
    assert all(s.kind == "dependent" for s in parts(u))
    assert list(parts(case("반대의견으로는 검사는 기록을 제출할 수 있다.")))[0].kind == "review"


def test_reasons_locators_only():
    d = dict(
        facts=[dict(start=1, end=3, paragraph=2, text="갑을", kind="record")], reason_digest="pin"
    )
    (row,) = reasons(d)
    assert "text" not in row and row["source"] == "pin"
    d["facts"][0]["end"] = 9
    assert not list(reasons(d))


def test_index_asof_and_verified_lookup():
    u = case("검사는 사건기록을 보관해야 한다.")
    a = context(
        u, law("법원은 기록을 송부해야 한다."), case("기록을 제출할 수 있다.", "p2.1", "2021-01-01")
    )
    idx = Doctrines(a)
    assert idx.stats()["units"] == 2
    db = sqlite3.connect(":memory:")
    idx.persist(db)
    assert db.execute("select count(*) from doctrines where predicate='의무'").fetchone() == (2,)
    assert db.execute("select day,fingerprint from snapshot").fetchone() == (
        a.engine.day,
        idx.snapshot,
    )
    db.close()
    a.engine.changed.add(u.ref)
    with pytest.raises(ValueError):
        idx.verify(u.key, idx.entries[u.key][1])


def test_not_every_candidate_is_a_checked_authority():
    u = replace(case("검사는 사건기록을 보관해야 한다."), status="discovery")
    assert Doctrines(context(u)).stats()["tiers"]["candidate"] == 1
    assert not Doctrines(context(replace(u, status="date_review"))).units


def test_opposing_dockets_block_both_sides():
    a = case("검사는 사건기록 원본을 법원에 송부할 수 있다.")
    b = replace(case(a.text.replace("있다", "없다"), "p2.1"), ref="18도9")
    g = Lineage(Doctrines(context(a, b)), {})
    assert g.hold == {a.key, b.key}
    g = Lineage(Doctrines(context(a, replace(b, text=a.text))), {})
    assert not g.hold and g.stats()["relations"]["repeated"] == 1


def test_citations_never_make_future_or_unknown_law_valid():
    u = case("법원은 형사소송법 제1조에 따라 기록을 교부해야 한다.")
    other = replace(case("검사는 보관할 수 있다.", "p2.1", "2019-01-01"), ref="19도3")
    doc = dict(
        day=u.day,
        docket=u.ref,
        court="전원합의체",
        citations=[dict(docket=other.ref, change_review=False)],
    )
    g = Lineage(Doctrines(context(u, other, law("법원은 확인한다."))), {"p1": doc})
    assert g.plenary == {u.ref} and g.missing["citation"] == 1
    assert {e.relation for e in g.edges} == {"statute_lookup"}
    with pytest.raises(ValueError):
        Lineage(g.index, {"p1": dict(doc, day="2022-02-02")})


def book(text):
    return dict(
        schema_version="0.1.0",
        manifest=dict(
            document_id="local",
            title="예시",
            edition="1",
            source_type="authored_fixture",
            rights_status="authored",
            page_start=1,
            page_end=1,
        ),
        pages=[dict(text=text, page_number=1, printed_page_label="1")],
    )


def test_commentary_never_mixes_academic_and_court_opinions():
    u = case("법원은 신청기록을 제출할 수 있다.")
    idx = Doctrines(context(u))
    h = Commentary(idx)
    h.ingest(
        book(
            "소수설은 제출을 부정한다. 대법원 17도13 판례는 “법원은 신청기록을 제출할 수 있다”라고 한다."
        ),
        "2019-01-01",
    )
    assert h.lookup("소수설에 의할 때", "제출")[0]["position"] == ["소수설"]
    hit = h.lookup("판례에 의할 때", "제출")[0]
    assert hit["targets"] == [u.key] and "truth" not in hit
    assert assess("“법원은 신청기록을 제출할 수 없다”", {u.key}, idx) == "conflict_review"
    assert assess("“법원은 신청기록을 제출할 수 있다”", {u.key}, idx) == "quote_aligned"
    assert requested("필자와 통설의 견해") == ["author", "통설"]
    with pytest.raises(ValueError):
        h.ingest(book("후대 해설"), "2022-11-21")


@pytest.mark.parametrize(
    "other",
    ["기록은 검사에 의하여 제출되었다.", "기록을 검사가 제출하였다.", "검사가 기록을 제출했다."],
)
def test_unambiguous_voice_and_order(other):
    assert reading("검사는 기록을 제출하였다.") == reading(other)
    assert reading(other) != reading("법원은 기록을 제출하였다.")
    assert reading(other) != reading("검사는 기록을 제출한다.")


def test_double_negative_duty_is_not_permission():
    a = reading("검사는 기록을 제출해야 한다.")
    assert a == reading("검사는 기록을 제출하지 않으면 안 된다.")
    assert a != reading("검사는 기록을 제출할 수 없는 것은 아니다.")
    assert a != reading("검사는 기록을 제출하지 않을 수 있다.")


def test_bound_ellipsis_in_reordered_assertions():
    q = "검사는 문서를 작성하였고 이를 제출하였다."
    assert reading(q) == reading("검사는 문서를 제출하였다. 그리고 검사는 문서를 작성하였다.")
    assert reading(q) != reading(q.replace("이를", "그 기록을"))
    assert reading(q) != reading("검사는 문서를 작성하거나 이를 제출하였다.")


@pytest.mark.parametrize(
    "a,b",
    [
        ("그 거래계약의 효력이 있다.", "그 거래계약의 효력이 없다."),
        ("이 전문서류는 엄격한 증명을 요한다.", "이 전문서류는 엄격한 증명을 요하지 않는다."),
        ("기록은 검사에 의하여 제출되었다.", "검사는 기록을 제출하지 않았다."),
        ("법원은 신청자료를 제출해야 한다.", "법원은 신청자료를 제출할 의무가 없다."),
        ("기록보관기간은 7일이다.", "기록보관기간은 8일이다."),
    ],
)
def test_counterexample_is_specific(a, b):
    assert refute(a, b).value is False
    assert refute(a, a).value is True


@pytest.mark.parametrize(
    "claim",
    [
        "검사는 기록을 제출할 수 있다.",
        "법원은 기록을 제출할 수 있다.",
        "신청이 있는 때에는 검사는 판결문을 제출할 수 있다.",
        "신청이 있는 때에는 검사는 기록을 제출해야 한다.",
        "신청이 있는 때에는 피고인은 기록을 제출할 수 있다.",
    ],
)
def test_missing_slots_and_reverse_implication_are_not_refutations(claim):
    a = refute("신청이 있는 때에는 검사는 기록을 제출할 수 있다.", claim)
    assert a.value is None and a.differences


def test_explicit_exception_against_universal():
    a = "법원은 사건기록을 교부해야 한다. 다만 신청이 없는 경우에는 법원은 사건기록을 교부할 의무가 없다."
    assert refute(a, "법원은 언제나 사건기록을 교부해야 한다.").value is False


def test_dated_transitions_and_unknown_role():
    h = History("甲은 2020년 3월 2일 9시에 피고인이 되었다. 甲은 2020년 2월 2일 13시에 피의자이다.")
    assert h.view("甲", "role", "2020-03-01")[-1].action == "피의자"
    assert h.bind("甲은 현재 기록을 제출할 수 있다.")[0].startswith("피고인은")
    assert h.bind("甲은 당시 기록을 제출할 수 있다.") is None
    assert not History("甲은 피고인이다. 甲은 피의자이다.").view("甲", "role")
    assert not History("甲은 피고인이다. 甲은 피의자라고 주장하였다.").view("甲", "role")


def test_evidence_trail_and_consent_are_party_specific():
    h = History(
        "甲은 2019년 2월 1일 9시에 수사단계에서 A문서를 수집했다. 甲은 2019년 2월 1일 13시에 공판단계에서 A문서를 제출하였다. 乙은 A문서에 대하여 동의했다."
    )
    assert [e.action for e in h.view("甲", "object:A문서")] == ["수집", "제출"]
    assert h.view("甲", "object:A문서", phase="수사")[0].action == "수집"
    assert h.fact("乙은A문서에대하여동의하였다")[0] is True
    assert h.fact("甲은A문서에대하여동의하였다")[0] is None


def test_withdrawal_is_not_an_automatic_finding_of_ineffectiveness():
    h = History(
        "甲은 2020년 3월 2일 9시에 문서에 대하여 동의했다. 甲은 2020년 3월 2일 11시에 문서에 대한 증거동의를 철회하였다."
    )
    assert len(h.view("甲", "consent:문서")) == 2
    assert h.fact("甲은문서에대하여동의하였다")[0] is None
    assert not History("乙은 2020년 2월 31일 1시에 피의자이다.").view("乙", "role")


def test_transitive_reference_keeps_scope_and_limits_hops():
    a = law("신청이 있는 경우에는 제2조제1항을 준용한다.")
    b = law("동의가 있는 경우에는 제3조제1항을 준용한다.", "cpa.2.1")
    c = law("법원은 서류를 교부해야 한다.", "cpa.3.1")
    units = context(a, b, c).units
    text, rows = expand(units, a.key)
    assert text == "신청이있는경우에는동의가있는경우에는법원은서류를교부해야한다"
    assert rows == [a, b, c]
    assert not expand(units, a.key, 1)
    assert not expand(context(a, b).units, a.key)
    assert not expand(context(a, b, replace(c, day="2016-01-01")).units, a.key)
    assert not expand(context(a, b, replace(c, text=a.text)).units, a.key)


def test_nested_witness_requires_active_parent():
    u = law(
        "법원은 서류를 교부해야 한다. 다만 이의가 있는 경우에는 법원은 서류를 교부할 의무가 없다. 다만 동의가 있는 경우에는 법원은 서류를 교부해야 한다."
    )
    t = "법원은 서류를 교부해야 한다."
    assert grounded(u, History("동의가 있다."), t) is None
    assert grounded(u, History("이의가 있다."), t) is None
    assert grounded(u, History("이의가 있다. 동의가 있다."), t)["branch"] == 2
    assert grounded(u, History("이의가 있다. 동의가 없다."), t)["truth"] is False
    assert grounded(u, History("이의가 없다."), t)["branch"] == 0
    assert grounded(u, History("이의가 있다. 이의가 없다."), t) is None


def opinion():
    a = '형사소송법 제1조는 법원은 특별한 자료를 기록해야 한다고 규정하고 있는데 여기서 말하는 "특별한 자료"란 접수된 모든 자료를 말하는 것이므로'
    return dict(
        법원명="대법원",
        판결유형="결정",
        사건번호="22초11",
        선고일자=20220102,
        판례정보일련번호=345678,
        판시사항="기록의 의미",
        판결요지=a,
        참조판례="",
        전문="【이유】" + a + " 이 사건에서 생략한다.",
    )


def test_opinion_must_have_reasons_and_unambiguous_majority():
    r = opinion()

    def entries(x):
        return opinion_rows([x], "2022-02-01")["entries"]

    assert len(entries(r)) == 1
    assert not opinion_rows([r], "2022-01-01")["entries"]
    assert not entries(dict(r, 판결유형="전원합의체 결정"))
    assert not entries(dict(r, 전문="【이유】별개의견" + r["판결요지"]))
    assert not entries(dict(r, 판결요지="정반대"))
    assert not entries(dict(r, 전문=r["판결요지"]))
    assert not entries(
        dict(r, 판결요지="[다수의견] 채택하지 않는다. [대법관 갑의 반대의견]" + r["판결요지"])
    )


def test_opinion_requires_both_definition_and_verbatim_statute():
    r = opinion_rows([opinion()], "2022-02-01")["entries"][0]
    u = law("법원은 특별한 자료를 기록해야 한다.", "cpa.1.0")
    t = "형사소송법 제1조(법원은 특별한 자료를 기록해야 한다)의 ‘특별한 자료’는 접수된 모든 자료를 말한다."
    assert resolve(r, t, {u.key: u}) == (True, [u])
    assert not resolve(r, t, {})
    assert not resolve(r, t.replace("모든", "일부"), {u.key: u})
    assert not resolve(r, t, {u.key: replace(u, text="기록할 수 있다.")})


def test_newer_corpus_does_not_unlock_unregistered_opinion_evidence():
    idx = Doctrines(context(law("서면으로 신청한다.")))
    with pytest.raises(ValueError):
        OpinionLinks(idx, {"entries": [], "warnings": []})


def test_statutory_definition_requires_exact_item_and_scope():
    u = replace(
        case(
            "형사소송법 제3조 제2호에서 규정한 ‘신청서’는 ‘특정한 청구를 기재한 문서’를 의미한다."
        ),
        title="신청서의 의미",
    )
    v = replace(law("다음과 같다. 1. 기타 서류 2. 신청서", "cpa.3.0"), items=True)
    t = "‘신청서’는 특정한 청구를 기재한 문서를 의미한다."
    idx = Doctrines(context(u, v))
    entry = idx.entries[u.key][-1]
    assert definition(idx, entry, t)["ids"] == [u.key, v.key]
    assert not definition(idx, entry, t.replace("특정한", "모든"))
    assert not definition(Doctrines(context(u)), entry, t)
    assert not definition(idx, replace(entry, tier="candidate"), t)


def test_date_and_snapshot_fail_closed(tmp_path):
    root = tmp_path / "checkout"
    root.mkdir()
    (root / ".git").mkdir()
    with pytest.raises(ValueError):
        export(None, root / "private.sqlite")
    for year in (2017, 2018):
        with pytest.raises(ValueError):
            prior.registered(year)
    r = dict(records=[dict(arms=dict.fromkeys(ARMS148, 1))], mutations={}, inventory={"count": 2})
    lock = freeze(r)
    r["records"][0]["arms"]["automatic"] = None
    assert lock != freeze(r)
    r["records"][0]["arms"]["automatic"] = 1
    r["inventory"]["count"] = 3
    assert lock["result"] != freeze(r)["result"]
    with pytest.raises(ValueError):
        validate_run(dict(year=2019), "", r, lock)


def test_direct_proof_on_missing_or_changed_source():
    u = law("법원은 문서를 작성할 수 있다.")
    idx = Doctrines(context(u))
    engine = object.__new__(Synthesis)
    engine.index = idx
    engine.extended = idx.units
    from law_rag.reasoning.exam_independent import proof

    p = proof("direct", True, [u])
    assert engine.verify(p)["trace"][0]["id"] == u.key
    with pytest.raises(ValueError):
        engine.verify(proof("cycle", True, [u, u]))
    with pytest.raises(ValueError):
        engine.verify(dict(p, hashes=["invalid"]))
    idx.asof.engine.sources.clear()
    with pytest.raises(ValueError):
        engine.verify(p)


def test_current_assignment_needs_single_role_and_nonconflicting_identity():
    assert not History("甲은 검사이다. 乙은 검사이다.").bind("甲은 현재 기록을 제출할 수 있다.")
    h = History("甲은 2019년 2월 2일 9시에 검사이다. 甲은 2019년 2월 2일 9시에 피고인이다.")
    assert not h.bind("甲은 현재 자료를 제출한다.")
    assert (
        History("甲은 자료에 대하여 동의하지 않았다.").fact("甲은자료에대하여동의하였다")[0]
        is False
    )


def test_private_commentary_has_no_power_to_change_a_vote(tmp_path):
    idx = Doctrines(context(case("법원은 신청기록을 제출할 수 있다.")))
    h = Commentary(idx)
    h.ingest(book("소수설에 의하면 기록을 제출할 수 없다."), "2019-09-09")
    assert h.stats()["documents"] == 1
    with pytest.raises(ValueError):
        h.ingest(book("통설에 의하면 기록을 제출한다."), "2019-09-09")
    assert not any("truth" in row or "text" in row for row in h.rows)
    assert idx.stats()["cases"] == 1


def test_dimension_and_quotation_scope_of_terms():
    assert refute("기록보관기간은 7개월이다.", "기록보관기간은 7일이다.").value is None
    assert not expand({}, "cpa.1.1")


def test_known_evidence_topics_remain_review_only():
    from law_rag.reasoning.exam_commentary import existing_reviews

    idx = Doctrines(context(law("법원은 신청자료를 검토한다.", "cpa.314.0")))
    refs = existing_reviews(idx, "", "진술불능과 제314조의 전문증거")
    assert refs["topics"]["hearsay"]["date_review"]
    assert refs["targets"] == ["cpa.314.0"]
    assert "truth" not in refs


@pytest.mark.parametrize("year", (2019, 2020))
def test_synthesis_metrics_match_frozen_generation_and_controls(year):
    lock = prior.read(prior.DATA / f"exam_synthesis_lock_{year}.json")
    metrics = prior.read(prior.DATA / f"exam_synthesis_metrics_{year}.json")
    older = prior.read(prior.DATA / f"exam_generalization_lock_{year}.json")
    from law_rag.reasoning.exam_opinion_links import PIN
    from law_rag.reasoning.exam_live import digest

    assert metrics["year"] == lock["year"] == year
    assert metrics["role"] == "development_regression"
    assert digest(lock) == metrics["lock"]
    assert lock["identical140"] and lock["baseline140"] == older["result"]
    assert lock["predictions"]["stage140"] == older["predictions"]["integrated"]
    assert lock["original_sources"] == PIN
    assert set(lock["predictions"]) == set(ARMS148)
    assert digest(metrics["mutations"]) == lock["mutations"]
    assert lock["inventory"]["commentary"]["documents"] == 0
    assert lock["spans"]["single_exact"] <= lock["spans"]["contained"] <= lock["spans"]["available"]
    for cohort in ("all", "distinct"):
        result = metrics[cohort]
        scores = result["scores"]
        assert result["confirmed_by_arm"]["integrated"] == result["confirmed"]
        for tag in ("automatic", "without_opinions", "stage140"):
            d = result["changes"][tag + "_to_integrated"]
            assert scores["integrated"]["correct"] - scores[tag]["correct"] == len(
                d["fixed"]
            ) - len(d["lost"])
        assert scores["rules"]["answered"] == result["routes"].get("deduction", 0)


def test_timed_majority_requires_every_anchor_and_exact_condition():
    e = dict(
        rule="period",
        text="이는항소법원이국선변호인에게통지를한다음피고인이사선변호인을선임함에따라선정을취소한경우에도마찬가지이다.이러한경우항소이유서제출기간은국선변호인또는피고인이통지를받은날부터계산해야한다",
        majority=True,
    )
    a = law("법원은 통지해야 한다.", "cpa.361-2.1")
    b = law("전항의 통지 전에 변호인의 선임이 있는 경우에는 통지해야 한다.", "cpa.361-2.2")
    c = law("항소인 또는 변호인은 전조의 통지를 받은 날로부터 계산한다.", "cpa.361-3.1")
    units = context(a, b, c).units
    claim = "항소법원이 국선변호인에게 통지를 한 후 피고인이 사선변호인을 선임함에 따라 선정을 취소한 경우 항소이유서 제출기간은 사선변호인이 통지를 받은 날부터 계산하여야 한다."
    assert resolve(e, claim, units) == (False, [a, b, c])
    assert not resolve(e, claim.replace("선정을 취소한", "선정을 고려한"), units)
    assert not resolve(dict(e, majority=False), claim, units)
    assert not resolve(e, claim, context(a, c).units)


def test_overlapping_article_numbers_do_not_cross_provisions():
    r = opinion_rows([opinion()], "2022-02-01")["entries"][0]
    u = law("법원은 특별한 자료를 기록해야 한다.", "cpa.1.0")
    assert not resolve(
        r,
        "형사소송법 제11조(법원은 특별한 자료를 기록해야 한다)의 ‘특별한 자료’는 접수된 모든 자료를 말한다.",
        {u.key: u},
    )
