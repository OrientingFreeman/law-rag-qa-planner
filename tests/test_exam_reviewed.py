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


@pytest.mark.parametrize(
    "name,scope,yes,no,condition,changed",
    [
        (
            "remote_storage",
            "압수·수색영장에 컴퓨터 등 정보처리장치에 저장된 전자정보만 기재되어 있는 경우 원격지 서버에 저장된 전자정보를 압수",
            "할 수 없다",
            "할 수 있다",
            "만 기재",
            "도 기재",
        ),
        (
            "recording_original",
            "녹음테이프의 대화내용이 중단되었다고 볼 만한 사정이 없다는 점만으로는 녹음테이프가 원본이라는 점이 증명된 것으로 볼 수",
            "없다",
            "있다",
            "점만으로는",
            "점과 다른 자료로",
        ),
        (
            "sentence_midpoint",
            "피고인이 제1심 판결 선고 시 소년에 해당하여 부정기형을 선고받았고 피고인만이 항소한 항소심에서 피고인이 성년에 이르러 제1심의 부정기형을 정기형으로 변경해야 할 경우 불이익변경금지 원칙 위반 여부를 판단하는 기준은 부정기형의",
            "장기와 단기의 중간형이다",
            "단기이다",
            "피고인만이",
            "검사만이",
        ),
    ],
)
def test_reviewed_scope_and_conclusion(name, scope, yes, no, condition, changed):
    p = next(r for r in mod.RULES if r.name == name).pattern()
    assert p.fullmatch(mod.compact(scope + yes))["expected"]
    assert p.fullmatch(mod.compact(scope + no))["opposite"]
    assert not p.fullmatch(mod.compact(scope.replace(condition, changed) + yes))


def test_reviewed_registry_and_missing_context():
    assert len({r.name for r in mod.RULES}) == len(mod.RULES)
    cases = mod.catalog().keys() | mod.supplement_catalog().keys()
    ambiguous = "재판장은 증인신문 전에 증인에게 먼저 위증의 벌을 경고한 다음 선서서에 따라 선서하도록 해야 하고, 증언거부권을 행사할 수 있음을 설명해야 한다."
    for r in mod.RULES:
        for key, anchor in r.sources:
            assert anchor and (
                key in mod.TEXTS
                or key in mod.QUOTES
                or key.startswith("cpa.")
                or key.split(".")[0] in cases
            )
        assert not r.pattern().fullmatch(mod.compact(ambiguous))


def test_reviewed_frozen_predictions(tmp_path):
    from tools.check_exam_reviewed import verify_answers

    with pytest.raises(ValueError, match="unfrozen"):
        verify_answers(tmp_path, tmp_path, {})


def single_choice(values, stem="옳은 것은?"):
    opts = [dict(position=i, body=str(i)) for i in range(1, 5)]
    q = dict(
        stem=stem,
        options=opts,
        passage="",
        extra="",
        units=[dict(kind="option", label=o["body"], body=o["body"]) for o in opts],
    )
    us = [
        dict(
            status="proposed" if v is not None else "unknown",
            truth=v,
            proposition=dict(
                method="requirement_alignment" if v is not None else None,
                hold="no_rule" if v is None else None,
                reviewed=dict(reason="no_scope"),
            ),
        )
        for v in values
    ]
    return q, us


@pytest.mark.parametrize(
    "values,stem,expected",
    [
        ([True, None, False, None], "옳은 것은?", 1),
        ([True, None, False, None], "옳지 않은 것은?", 3),
        ([True, None, False, None], "가장 적절한 것은?", None),
        ([True, None, True, True], "가장 적절하지 않은 것은?", 2),
        ([False, False, False, None], "옳은 것은?", 4),
        ([True, None, True, False], "옳은 것은?", None),
        ([True, None, None, None], "옳은 것은?", None),
    ],
)
def test_question_reasoning_never_fills_units(values, stem, expected):
    from law_rag.reasoning.exam_evaluation import decide_reviewed

    q, us = single_choice(values, stem)
    assert decide_reviewed(q, us)[0] == expected
    assert [u["truth"] for u in us] == values
    us[1]["status"] = "conflict"
    assert decide_reviewed(q, us)[0] is None


def test_statement_constraints():
    from law_rag.reasoning.exam_evaluation import decide_reviewed

    q, us = single_choice([True, False, True, None], "설명으로 옳은 것만을 모두 고르면?")
    q["units"] = [dict(label=k, kind="statement", body=k) for k in "ㄱㄴㄷㄹ"]
    for o, s in zip(q["options"], ["ㄱ, ㄷ", "ㄴ, ㄷ", "ㄷ, ㄹ", "ㄱ, ㄹ"]):
        o["body"] = s
    assert decide_reviewed(q, us) == (1, "combination_elimination")
    for s in ["ㄱ, ㄷ, ㄹ", "ㄱ, ㄷ", "ㄱ, ㄱ", "ㄱ, ㅁ"]:
        q["options"][3]["body"] = s
        assert decide_reviewed(q, us)[0] is None


@pytest.mark.parametrize(
    "text,verdict",
    [
        (
            "약식명령에 피고인만 정식재판을 청구한 경우에 피고인의 출석 없이 판결을 선고할 수 있다.",
            True,
        ),
        (
            "약식명령에 피고인만 정식재판을 청구한 경우에 피고인의 출석 없이 판결을 선고할 수 없다.",
            False,
        ),
        (
            "약식명령에 검사만 정식재판을 청구한 경우에 피고인의 출석 없이 판결을 선고할 수 있다.",
            None,
        ),
        ("보관이 어렵거나 가치가 없으면 모두 폐기할 수 있다.", None),
    ],
)
def test_custody_boundaries(text, verdict):
    matches = [m for r in mod.CUSTODY if (m := r.pattern().fullmatch(mod.compact(text)))]
    assert [bool(m["expected"]) for m in matches] == ([] if verdict is None else [verdict])


def test_verified_excerpt_dates_and_changes():
    from law_rag.reasoning.exam_excerpts import resolve

    key = "quote.records"
    row = mod.QUOTES[key]
    year = int(row["day"][:4])
    assert not resolve(mod.QUOTES, key, year, {})
    assert resolve(mod.QUOTES, key, year + 1, {}).text == row["text"]
    assert not resolve(mod.QUOTES, key, year + 1, {row["ref"]: {"changed"}})


def test_verify_judgment_excerpt():
    from law_rag.reasoning.exam_excerpts import audit

    text = "처분은 위법하지 않다."
    raw = f'<input id="precSeq" value="99999"><span>[대법원 2020. 2. 3. 선고 2019도12 판결]</span><h4 id="jun-99999"></h4><h5>【이 유】</h5><p class="pty4_dep1">{text}</p>'.encode()
    row = dict(
        source="p99999",
        section="jun",
        paragraph=0,
        start=0,
        text="처분은",
        ref="2019도12",
        day="2020-02-03",
        digest=fingerprint(text),
    )
    audit(row, raw)
    for change in [
        dict(start=1),
        dict(source="p99998"),
        dict(text="처분이"),
        dict(digest=""),
        dict(ref="2019도13"),
    ]:
        with pytest.raises(ValueError):
            audit(dict(row, **change), raw)


def test_specific_exception_cannot_imply_unconditional_opposite():
    r = next(r for r in mod.RULES if r.name == "traffic")
    assert r.pattern().fullmatch(r.scope + "위법하다")["opposite"]
    assert not r.pattern().fullmatch(r.scope + "항상적법하다")


@pytest.mark.parametrize(
    "claim,expected",
    [
        (
            "제1심 형사사건에 관하여 지방법원 본원과 지원 사이의 관할의 분배는 토지관할의 분배에 해당한다.",
            True,
        ),
        (
            "제1심 형사사건에 관하여 지방법원 본원과 지원 사이의 관할의 분배는 토지관할의 분배에 해당하지 않는다.",
            False,
        ),
        (
            "제1심 민사사건에 관하여 지방법원 본원과 지원 사이의 관할의 분배는 토지관할의 분배에 해당한다.",
            None,
        ),
        ("재심청구사건에서는 증거보전절차는 허용되지 않는다.", True),
        ("재심심판절차에서는 증거보전절차는 허용되지 않는다.", None),
    ],
)
def test_holdings_predicate_contrasts(claim, expected):
    matches = [m for r in mod.RULES if (m := r.pattern().fullmatch(mod.compact(claim)))]
    assert [bool(m["expected"]) for m in matches] == ([] if expected is None else [expected])


def test_retrial_on_the_merits_does_not_establish_penalty_after_pardon():
    claim = "특별사면으로 형 선고의 효력이 상실된 유죄의 확정판결에 대하여 재심개시결정이 이루어져 재심심판법원이 심급에 따라 다시 심판한 결과 유죄로 인정되는 경우 원판결보다 중하지 아니한 형을 선고하여야 한다."
    assert not any(r.pattern().fullmatch(mod.compact(claim)) for r in mod.RULES)


def test_court_rule_cannot_be_backdated():
    from law_rag.reasoning.exam_provisions import resolve

    assert resolve(mod.TEXTS, "law.credit", 2023) is None
    assert resolve(mod.TEXTS, "law.credit", 2026).source == "l228983"
    assert resolve(mod.TEXTS, "law.inspect", 2025) is None


def test_provision_article_context_and_edition():
    from law_rag.reasoning.exam_provisions import extract

    raw = (
        '<input id="lsId" value="005988"><input id="lsNm" value="형사소송규칙">'
        '<input id="lsiSeq" value="112233"><input id="efYd" value="20210101">'
        '<p class="pty1_p4">제5조의2(신청) ① 신청인</p>'
        '<p class="pty1_de2h">1. 당사자</p><p class="pty1_de2_1">② 처리</p>'
    ).encode()
    assert extract(raw, "l112233", "005988")[1] == {"5-2.1": "신청인 1. 당사자", "5-2.2": "처리"}
    for k, law in (("l112233", "001671"), ("l112234", "005988")):
        with pytest.raises(ValueError):
            extract(raw, k, law)


@pytest.mark.parametrize(
    "text,expected",
    [
        ("배심원은 법원의 증거능력에 관한 심리에 관여할 수 있다.", False),
        ("배심원은 법원의 증거능력에 관한 심리에 관여할 수 없다.", True),
        ("배심원은 법원의 증명력에 관한 심리에 관여할 수 없다.", None),
        (
            "피고인은 증거보전절차의 처분에 관한 서류와 증거물의 열람 또는 등사를 판사에게 신청할 수 있다.",
            True,
        ),
        (
            "제3자는 증거보전절차의 처분에 관한 서류와 증거물의 열람 또는 등사를 판사에게 신청할 수 있다.",
            None,
        ),
    ],
)
def test_procedure_scope(text, expected):
    m = [v for r in mod.RULES if (v := r.pattern().fullmatch(mod.compact(text)))]
    assert [bool(x["expected"]) for x in m] == ([] if expected is None else [expected])


def test_condition_is_bound_to_stem_only(monkeypatch, review):
    from law_rag.reasoning.exam_conditions import asks_unavailability
    from law_rag.reasoning.exam_authorities import Unit

    stem = "다음 중 형사소송법 제314조의 진술불능사유에 해당하는 경우만을 모두 고르면?"
    body = "법정에 출석한 증인이 증언거부권을 행사하여 증언을 거부한 경우"
    monkeypatch.setattr(
        review,
        "resolve",
        lambda key, text: Unit(key, key, "test", text, "p123456", "2020-01-01", "precedent_review"),
    )
    assert asks_unavailability(stem)
    for other in (
        "",
        stem.replace("314", "313"),
        stem.replace("해당하는", "해당하지 않는"),
        stem.replace("진술불능사유", "증거능력"),
    ):
        assert not asks_unavailability(other)
        assert not review.review(body, frame(), [], statement_stem=other)
    f = frame()
    assert review.review(body, f, [], statement_stem=stem)[0]["truth"] is False
    assert f["reviewed"]["condition"] == "cpa.314.0"
    assert not review.review(
        "노인성 치매로 인한 기억력 장애 등이 있는 경우", frame(), [], statement_stem=stem
    )
    assert not review.review(body, frame(), [], statement_stem=stem, passage="별도 지문")


def test_condition_elimination_preserves_partial_statement():
    from law_rag.reasoning.exam_evaluation import decide_reviewed

    q, us = single_choice(
        [False, None, False, True],
        "형사소송법 제314조의 진술불능사유에 해당하는 경우만을 모두 고른 것은?",
    )
    q["units"] = [dict(label=k, kind="statement", body=k) for k in "ㄱㄴㄷㄹ"]
    for o, labels in zip(q["options"], ["ㄱ, ㄹ", "ㄱ, ㄴ", "ㄴ, ㄹ", "ㄷ, ㄹ"]):
        o["body"] = labels
    assert decide_reviewed(q, us) == (None, "context_review")
    for u in us:
        u["proposition"]["reviewed"]["condition"] = "cpa.314.0"
    assert decide_reviewed(q, us) == (3, "combination_elimination")
    assert us[1]["truth"] is None
