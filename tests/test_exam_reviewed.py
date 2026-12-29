"""Artificial authorities test evidence gates without needing a downloaded cache."""

from dataclasses import replace
from types import SimpleNamespace

import pytest
from law_rag.reasoning import exam_reviewed as mod
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_sources import fingerprint

CLAIM = "변호인은 소송계속 중의 관계 서류 또는 증거물을 열람하거나 복사할 수 있다."


def frame():
    return dict(
        hold="no_rule",
        authority=dict(reason="retrieval_only"),
        alignment=dict(reason="partial"),
        application=dict(reason="no_scope"),
        diagnosis={},
    )


@pytest.fixture
def review(monkeypatch):
    key = "cpa.35.1"
    text = mod.TRIAL[0].sources[0][1] + "."
    row = dict(text=text)
    doc = dict(id="l242053", day="2022-09-10", rows={key: row})
    later = dict(doc, id="l265773", day="2025-01-17")
    specs = {d["id"]: dict(digest=fingerprint(d)) for d in (doc, later)}
    monkeypatch.setattr(mod, "manifest", lambda: specs)
    u = Unit(key, "35", "기록", text, doc["id"], doc["day"], "edition_review")
    bank = SimpleNamespace(
        year=2024, units={key: u}, edition=doc, next_edition=later, corroborated=set()
    )
    return mod.Review(bank, SimpleNamespace(year=2024))


@pytest.mark.parametrize(
    "claim,truth",
    [
        (CLAIM, True),
        (CLAIM.replace("있다", "없다"), False),
        ("피고인은 소송계속 중의 관계 증거물을 열람할 수 있다.", True),
    ],
)
def test_scoped_right(review, claim, truth):
    f = frame()
    assert review.review(claim, f, [])[0]["truth"] is truth
    assert f["reviewed"]["proofs"][0]["anchors"][0]["id"] == "cpa.35.1"
    assert "관계서류" not in str(f["reviewed"])


@pytest.mark.parametrize(
    "claim",
    [
        CLAIM.replace("변호인", "검사"),
        CLAIM.replace("소송계속 중의", "종결 후의"),
        CLAIM + " 예외가 있다.",
        CLAIM.replace("열람", "삭제"),
        CLAIM.replace("할 수 있다", "해야 한다"),
    ],
)
def test_scope_mutation(review, claim):
    assert not review.review(claim, frame(), [])


def test_incomplete_and_changed_edition(review):
    later = review.bank.next_edition
    review.bank.next_edition = None
    assert not review.review(CLAIM, frame(), [])
    review.bank.next_edition = dict(later, rows={})
    assert not review.review(CLAIM, frame(), [])
    review.bank.next_edition = dict(later, day="2025-02-01")
    with pytest.raises(ValueError):
        review.review(CLAIM, frame(), [])


def test_context_conflict_and_veto(review):
    assert not review.review(CLAIM, frame(), [], passage="별도 지문")
    assert not review.review(CLAIM, dict(frame(), hold="fragment"), [])
    assert not review.review(CLAIM, dict(frame(), llm={"reason": "force_conflict"}), [])
    prior = [dict(truth=False)]
    assert review.review(CLAIM, frame(), prior) is prior
    opposite = replace(mod.TRIAL[0], expected=mod.CAN[1], opposite=mod.CAN[0])
    review.rules.append((opposite, opposite.pattern()))
    f = frame()
    assert not review.review(CLAIM, f, []) and f["reviewed"]["reason"] == "conflict"


def test_combination_needs_every_source(review):
    rule = replace(mod.TRIAL[0], sources=mod.TRIAL[0].sources + (("cpa.35.2", "별도근거"),))
    review.rules = [(rule, rule.pattern())]
    f = frame()
    assert not review.review(CLAIM, f, []) and f["reviewed"]["blocked"] == "cpa.35.2"


@pytest.mark.parametrize(
    "name,base,yes,no",
    [
        (
            "witness_compulsion",
            "법원은 정당한 사유 없이 법원의 소환에 응하지 아니하는 증인을 ",
            "구인할 수 있다",
            "구금할 수 있다",
        ),
        ("examination_order", "재판장은 신문순서를 변경", "할 수 있다", "할 수 없다"),
        (
            "catalogue_access",
            "검사는 서류 등의 목록의 열람·등사를 거부",
            "할 수 없다",
            "할 수 있다",
        ),
        ("jurisdiction_inquiry", "법원은 직권으로 관할을 조사", "하여야 한다", "할 의무가 없다"),
        (
            "custody_jurisdiction",
            "상소 중 소송기록이 원심법원에 있는 경우 구속기간의 갱신의 결정은 ",
            "원심법원이 해야 한다",
            "상소법원이 해야 한다",
        ),
    ],
)
def test_licensed_contrast(name, base, yes, no):
    pattern = next(r for r in mod.RULES if r.name == name).pattern()
    assert pattern.fullmatch(mod.compact(base + yes))["expected"]
    assert pattern.fullmatch(mod.compact(base + no))["opposite"]
    assert not pattern.fullmatch(mod.compact("다만 " + base + yes))
    assert not pattern.fullmatch(mod.compact(base + no + "는 예외가 있다"))


def test_case_change_and_opinion_guards(monkeypatch, review):
    from law_rag.reasoning.exam_precedents import PrecedentIndex
    from law_rag.reasoning.exam_precedent_sources import rule, spec

    row = dict(title="절차", text="임시 접수에는 기한이 있다.")
    row["rule"] = rule(row)
    doc = dict(
        id="p99011",
        day="2020-02-01",
        docket="2019도99011",
        rows={"1": row},
        citations=[],
        facts=[],
        linked=[],
    )
    idx = PrecedentIndex({"p99011": doc}, 2024)
    specs = {"p99011": spec(doc)}
    monkeypatch.setattr(mod, "catalog", lambda: specs)
    r = mod.Rule("example", (("p99011.1", "기한이 있다"),), "임시접수에는기한이", "있다", "없다")
    engine = mod.Review(review.bank, idx, [r])
    assert engine.review("임시 접수에는 기한이 없다.", frame(), [])[0]["truth"] is False
    idx.changed[doc["docket"]].add("p99010")
    assert not engine.review(row["text"], frame(), [])
    idx.changed.clear()
    row["rule"]["separate_opinion"] = True
    with pytest.raises(ValueError):
        engine.review(row["text"], frame(), [])
    specs["p99011"] = spec(doc)
    assert not engine.review(row["text"], frame(), [])


@pytest.mark.parametrize(
    "prefix", ["피고인이 타인의 성명을 모용한 경우", "피의자가 다른 사람의 성명을 모용한 경우"]
)
def test_identity_application(prefix):
    r = next(r for r in mod.RULES if r.name == "identity_leave")
    s = prefix + " 검사가 공소장의 피고인 표시를 정정함에 있어 법원의 허가"
    assert r.pattern().fullmatch(mod.compact(s + "가 필요 없다"))["expected"]
    assert r.pattern().fullmatch(mod.compact(s + "를 요한다"))["opposite"]
    assert not r.pattern().fullmatch(mod.compact(s.replace("표시", "범죄사실") + "를 요한다"))


def test_supplement_membership_and_isolation(tmp_path, monkeypatch):
    import json
    from law_rag.reasoning import exam_precedent_sources as sources
    from law_rag.reasoning.exam_precedents import PrecedentIndex
    from law_rag.reasoning.exam_authorities import AuthorityIndex

    assert not sources.catalog().keys() & sources.supplement_catalog().keys()
    row = dict(title="허가", text="임시 증명은 가능하다.")
    row["rule"] = sources.rule(row)
    doc = dict(
        id="p99001",
        day="2013-01-01",
        docket="2012도99001",
        rows={"1": row},
        citations=[],
        facts=[],
        linked=[],
    )
    extra = {"p99001": sources.spec(doc)}
    monkeypatch.setattr(sources, "supplement_catalog", lambda: extra)
    monkeypatch.setattr(mod, "supplement_catalog", lambda: extra)
    cache = tmp_path / "extra"

    def save(data):
        cache.write_text(json.dumps(dict(schema=sources.SCHEMA, cases=data)))

    save([doc])
    with pytest.raises(ValueError):
        sources.load_cases(cache)
    base = PrecedentIndex({}, 2026)
    bank = AuthorityIndex({}, 2026)
    engine = mod.Review(bank, base, supplement=sources.load_cases(cache, supplement=True))
    assert engine.resolve("p99001.1", "임시 증명") and not base.docs
    for malformed in ([], [doc, doc], [dict(doc, docket="2012도2")]):
        save(malformed)
        with pytest.raises(ValueError):
            sources.load_cases(cache, supplement=True)
    with pytest.raises(ValueError):
        mod.Review(bank, base, supplement={})


@pytest.mark.parametrize(
    "text,expected",
    [
        (
            "약식명령에 대한 정식재판절차에서 유죄판결이 확정된 경우 재심청구의 대상은 유죄의 확정판결이다.",
            True,
        ),
        (
            "약식명령에 대한 정식재판절차에서 유죄판결이 확정된 경우 재심청구의 대상은 약식명령이다.",
            False,
        ),
        (
            "약식명령에 대한 정식재판절차에서 무죄판결이 확정된 경우 재심청구의 대상은 약식명령이다.",
            None,
        ),
    ],
)
def test_retrial_scope(text, expected):
    r = next(r for r in mod.RULES if r.name == "retrial_object")
    m = r.pattern().fullmatch(mod.compact(text))
    assert (bool(m["expected"]) if m else None) is expected
