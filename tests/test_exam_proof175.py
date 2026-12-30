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


def test_nested_exceptions_and_cumulative_requirements():
    from law_rag.reasoning.exam_guard_proof import Conditions

    guard = Conditions(
        ("applied", "timely"),
        ("written", "oral"),
        ("withdrawn",),
        Conditions(("bar",), exception=Conditions(("renewal",))),
    )
    facts = dict(
        applied=True, timely=True, written=False, oral=True, withdrawn=False, bar=True, renewal=True
    )
    assert guard.holds(facts)
    assert guard.holds(dict(facts, renewal=False)) is False
    assert guard.holds(dict(facts, withdrawn=None)) is None
    assert guard.holds(dict(facts, written=False, oral=False)) is False
    assert guard.holds(dict(facts, bar=False, renewal=None)) is True
    with pytest.raises(ValueError):
        guard.holds(dict(facts, timely=1))


def test_decisions_are_not_overridden_by_frequency():
    from law_rag.reasoning.exam_guard_proof import merge

    c = dict(state="TRUE", proofs=[dict(truth=True)])
    r = merge(c, [dict(truth=False), dict(truth=True)])
    assert r["state"] == "CONFLICT" and len(r["proofs"]) == 2 and r["review"]
    assert merge(r, [dict(truth=True)]) == r
    assert merge(dict(c, review=True), [dict(truth=False)])["review"]


def test_do_not_infer_opposite_from_missing_guard():
    from law_rag.reasoning.exam_guard_proof import conditional

    text = "법원은 기록을 보존해야 한다. 다만, 신청이 있는 경우에는 그러하지 아니하다."
    assert conditional(text, "신청이 있는 경우에는 법원은 기록을 보존할 의무가 없다.")[1] is True
    assert conditional(text, "법원은 기록을 보존할 의무가 없다.") is None
    assert conditional(text, "신청이 있는 경우에는 법원은 기록을 보존할 수 없다.") is None


def test_exclusion_needs_complete_object_law_and_effect():
    from law_rag.reasoning.exam_scope_pairs import project

    item = dict(
        kind="nonapplication",
        fragment="의사결정과정에서참고자료로법원에증거로제출되는문서는그서류의존재그자체가문제되므로이에대하여는형사소송법제10조의2에서정한일반법칙이적용될여지가없다",
    )
    claim = "의사결정과정에서참고자료로법원에증거로제출되는문서에대하여는형사소송법제10조의2에따른일반법칙이적용된다"
    table = {"cpa.10-2.0": U}
    assert project(item, claim, table)[1] is False
    assert project(item, claim, {}) is None
    assert project(item, claim.replace("문서", "사진"), table) is None


def test_missing_companion_prevents_duty_finding():
    from law_rag.reasoning.exam_guard_proof import statutory

    k = "cpa.279-2.1"
    laws = {
        k: "법원은확인을위하여필요한경우에는직권으로또는피고인의신청에의하여결정으로위원을지정하여공판준비및공판기일등소송절차에참여하게할수있다"
    }
    claim = "법원은피고인의신청이있는경우에는위원을지정하여소송절차에참여하게해야한다"
    assert statutory(k, claim, laws) is None
    laws["cpa.279-4.1"] = "제279조의2제1항에따라참여시키는경우위원을지정한다"
    assert statutory(k, claim, laws)[1] is False
    assert statutory(k, claim.replace("피고인", "검사"), laws) is None


def test_locks_checked_before_grading(tmp_path, monkeypatch):
    from tools import score_proof175 as sc

    years = []
    monkeypatch.setattr(sc.prior, "paper", lambda folder, y: (dict(year=y), None))
    monkeypatch.setattr(sc, "read", lambda path: {})

    def verify(b, *args):
        years.append(b["year"])
        if len(years) == 2:
            raise ValueError("second lock changed")

    monkeypatch.setattr(sc, "verify", verify)
    with pytest.raises(ValueError, match="second lock changed"):
        sc.grade(*([tmp_path] * 4))
    assert years == [2019, 2020]


def test_both_reserved_papers_rejected_before_loading_files():
    from tools.run_proof175 import restore

    for year in (2017, 2018):
        with pytest.raises(ValueError, match="development batches only"):
            restore(None, year)


def test_vectors_cannot_use_the_issue_heading_or_the_answer():
    from tools.compare_grounded_search import LegalVectors, rerank

    x = replace(U, key="a", text="법원은 기록을 심사한다.")
    y = replace(U, key="b", text="피고인이 서류의 열람을 신청하였다.")
    q = "서류의 열람을 신청"
    first = LegalVectors({"a": x, "b": y}).rank(q)
    assert first[0] == "b"
    assert first == LegalVectors({"a": replace(x, title=q), "b": replace(y, title="")}).rank(q)
    row = dict(logits={"a": 1, "b": 2}, dense=["a", "b"], lexical=["b", "a"], expected="a")
    assert rerank(row, first) == rerank(dict(row, expected="b"), first)


def test_public_proof_reports_only_contain_aggregates():
    from tools.run_proof175 import ARMS, DATA, PINS, read, digest
    from tools.score_contribution import pct

    for year in (2019, 2020):
        lock = read(DATA / f"exam_proof175_lock_{year}.json")
        previous = read(DATA / f"exam_authorities_lock_{year}.json")
        result = read(DATA / f"exam_proof175_metrics_{year}.json")
        assert result["role"] == "development_regression" and result["year"] == year
        assert lock["reference"] == previous["result"] and lock["certificates"] == PINS[year]
        assert result["lock"] == digest(lock) and "records" not in result and "packet" not in result
        assert lock["predictions"]["complete170"] == previous["predictions"]["complete170"]
        assert sum(result["audit"]["states"].values()) == result["all"]["claims"]
        assert (
            result["all"]["confirmed"]
            == result["all"]["previous"]
            + result["diagnostics"]["gained"]
            - result["diagnostics"]["withdrawn"]
        )
        assert sum(result["audit"]["missing"].values()) == lock["questions"]
        for mode in ("all", "distinct"):
            r = result[mode]
            assert r["coverage"] == pct(r["confirmed"], r["claims"])
            assert set(r["scores"]) == set(ARMS)
            for name, score in r["scores"].items():
                assert score["correct"] <= score["answered"] <= score["questions"]
                assert score["questions"] == score["answered"] + score["abstained"]
                assert score["percent"] == pct(score["correct"], score["questions"])
            if mode == "all":
                assert r["scores"]["complete175"]["answered"] <= result["audit"]["missing"].get(
                    "0", 0
                )
    lex = read(DATA / "exam_proof175_retrieval.json")
    vectors = read(DATA / "exam_proof175_vectors.json")
    assert lex["sample"] == vectors["sample"] and lex["snapshot"] == vectors["snapshot"]
    assert lex["scores"]["bm25"] == vectors["scores"]["bm25"]
    for stats in (lex, vectors):
        for v in stats["scores"].values():
            assert v["top1"] <= v["top5"] <= v["top10"] <= v["queries"]


def test_source_variant_coverage():
    from tools.check_claim_variants import variants
    from tools.run_proof175 import DATA, read

    changes = dict(variants("법원은 3일 이내에 처리한다."))
    assert changes["number"].startswith("법원은 4일")
    assert changes["participant"].startswith("검사")
    data = read(DATA / "exam_proof175_variants.json")
    assert data["role"] == "matched_rule_only"
    for metric in data["metrics"].values():
        assert metric["tested"] == metric["abstained"] + metric["unchanged"] + metric["reversed"]
