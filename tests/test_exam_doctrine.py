from dataclasses import replace
from types import SimpleNamespace
import pytest
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_doctrine import parts, extract_unit, reasons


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


import sqlite3
from law_rag.reasoning.exam_doctrine_index import Doctrines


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


from law_rag.reasoning.exam_lineage import Lineage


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


from law_rag.reasoning.exam_commentary import Commentary, requested, assess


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


from law_rag.reasoning.exam_readings import reading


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


from law_rag.reasoning.exam_refutation import assess as refute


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


from law_rag.reasoning.exam_history import History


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
