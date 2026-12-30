from dataclasses import replace
import pytest
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_claim_audit import annotations, ticket, inventory, obstacle

U = Unit("p1.1", "18도1", "제목", "법원은 신청을 받아야 한다.", "p1", "2018-02-01", "discovery")


def test_blind_review_binds_text_and_source():
    a = ticket("a", U.day, "신청을 수리한다.", "", [U])
    assert not annotations([a], [a])
    with pytest.raises(ValueError):
        ticket("a", "2017-12-31", "claim", "", [U])
    b = dict(
        a,
        value=False,
        reason="해당 문구와 반대",
        citations=[dict(id=U.key, start=0, end=3, quote="법원은")],
    )
    assert annotations([a], [b]) == {a["id"]: False}
    for change in (
        dict(value=1),
        dict(input={}),
        dict(citations=[]),
        dict(citations=[dict(id=U.key, start=-1, end=3, quote="법원은")]),
    ):
        with pytest.raises(ValueError):
            annotations([a], [dict(b, **change)])
    with pytest.raises(ValueError):
        annotations([a, a], [b, b])


def test_audit_distinguishes_condition_and_missing_sources():
    c = dict(state="CONDITIONAL", claim="x")
    assert obstacle(c, dict(signals=["review_only", "unresolved_condition"])) == "review_only"
    assert obstacle(dict(c, blocked=["change"]), dict(signals=[])) == "authority_review"
    row = dict(checks=[c], audit=[dict(id="y", before="interpretation", claim="x")])
    assert inventory([row])["missing"] == {"1": 1}
    with pytest.raises(ValueError):
        inventory([row, row])


def test_dual_binding_needs_reason_summary_and_issue():
    from law_rag.reasoning.exam_reason_binding import attest
    from law_rag.reasoning.exam_reason_catalog import extract

    u = replace(
        U, text="사건을 담당한 법원은 당사자의 서면 신청이 있는 경우에 기록을 보존하여야 한다."
    )
    row = dict(전문="【이 유】" + u.text, 판결요지=u.text, 판시사항="제목")

    def run(row):
        return attest(u, dict(extract(row), ref=u.ref, day=u.day), row)

    assert run(row)[0]["kind"] == "whole"
    for alt in (
        dict(전문="【이 유】판단이 다르다."),
        dict(전문=row["전문"] + " 반대의견"),
        dict(판시사항="누락"),
        dict(판결요지="다른 문장"),
    ):
        assert not run(dict(row, **alt))
    with pytest.raises(ValueError):
        attest(u, dict(extract(row), ref=u.ref, day=u.day), dict(row, 전문="changed"))


def test_narrow_reason_projection_is_not_whole_authority():
    from law_rag.reasoning.exam_reason_binding import attest
    from law_rag.reasoning.exam_reason_catalog import extract

    start = "기타 사정이 있는 것으로 판단되는데 "
    part = "원진술의 내용인 사실이 요증사실인 경우에는 전문증거이나 원진술의 존재 자체가 요증사실인 경우에는 본래증거이지 전문증거가 아니다."
    row = dict(전문="【이 유】" + part, 판결요지=start + part, 판시사항="제목")
    v = attest(replace(U, text=start + part), dict(extract(row), ref=U.ref, day=U.day), row)
    assert [p["kind"] for p in v] == ["classification"]


def test_rank_uses_bodies_and_independent_citation_channels():
    from law_rag.reasoning.exam_grounded_search import LegalIndex

    v = replace(U, key="v", ref="18도2", text="신청에 따른 결정의 고지")
    w = replace(U, key="w", title="other")
    ix = LegalIndex({x.key: x for x in (U, v, w)}, U.day, [(v.ref, U.ref)])
    r = ix.find("", "신청을 받아야 하는지 여부")
    assert len(r["channels"]["scoped"]) == 2 and v.key in r["channels"]["citation"]
    assert ix.find("", "형사소송법 제10조의 신청")["missing"]
    with pytest.raises(ValueError):
        LegalIndex({U.key: U}, "2018-01-01")


def test_active_passive_and_stable_modal_scope():
    from law_rag.reasoning.exam_scope_pairs import predicate_pair as match

    assert match("법원은 신청을 기각한다.", "신청은 법원에 의하여 기각된다.")
    assert match("법원은 신청을 기각한다.", "신청은 검사에 의하여 기각된다.") is None
    assert match("법원은 신청을 기각할 수 없는 것은 아니다.", "법원은 신청을 기각할 수 있다.")
    assert match("검사는 신청을 제출할 수 있다.", "검사는 신청을 제출하여야 한다.") is None
    assert match("검사는 신청을 제출할 수 있다.", "검사는 신청을 제출할 수 없다.") is False
    assert match("모든 신청은 접수된다.", "일부 신청은 접수된다.") is None
    assert match("신청이 있는 경우에만 효력이 있다.", "신청이 있는 경우에는 효력이 있다.") is None


def test_definition_requires_operative_law_and_cannot_swap_term():
    from law_rag.reasoning.exam_scope_pairs import definition

    s = '형사소송법제20조제1항본문은"청구를받은날부터다."고규정하고있는바여기서청구를받은다함은송달을의미하고송달은도달을말한다'
    t = "형사소송법 제20조제1항의 '청구를 받은'은 송달을 의미하고 여기서 송달은 도달을 말한다."
    units = {"cpa.20.1": replace(U, text="청구를 받은 날부터다.")}
    assert definition(s, t.replace(" ", "").rstrip("."), units)
    assert definition(s, t.replace(" ", "").rstrip("."), {}) is None
    assert definition(s, t.replace(" ", "").rstrip(".").replace("받은", "보낸"), units) is None
