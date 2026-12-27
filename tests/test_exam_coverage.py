"""Stage 29 checks use synthetic paragraphs. The live-source replay checks real case digests."""

import json
from types import SimpleNamespace
import pytest

from law_rag.reasoning import exam_coverage as coverage
from law_rag.reasoning import exam_projections as rules
from law_rag.reasoning.exam_authorities import AuthorityIndex
from law_rag.reasoning.exam_entailment import YES, NO, UNKNOWN
from law_rag.reasoning.exam_requirement_alignment import review
from law_rag.reasoning.exam_sources import fingerprint
from tools import evaluate_choices as cli


def bank_for(texts, year=2026):
    rows = {
        key: dict(text=t, items="1." in t, title="기록절차의 결정", caution=False)
        for key, t in texts.items()
    }
    return AuthorityIndex({"l90001": dict(day="2022-10-10", id="l90001", rows=rows)}, year)


def project(bank, text):
    return rules.project(bank, text, [u for u, _ in bank.rank(text, 8)])


CONDITION = "신청이 있는 때에는 "
FIRST = "법원은 기록을 공개할 수 있다."
SECOND = "법원은 비용을 청구할 수 있다."
AND = "법원은 기록을 공개할 수 있고, 비용을 청구할 수 있다."
RULE = "법원은 서면을 제출해야 한다."
CLAIM = "법원은 서면을 제출할 필요는 없다."
AFTER = "검사는 기일을 신청할 수 있다. 이 경우 그 결정에 대하여 불복할 수 없다."
LIST = "법원은 심리절차에서 다음 행위를 할 수 있다. 1. 비용을 산정하는 행위 2. 기일을 정하는 행위"
REF = "제921조의2의 결정이 취소된 때에는 기록을 갱신하여야 한다. 단, 양쪽이 동의한 때에는 그러하지 아니하다."
TARGET = "법원은 기록절차를 개시할 것을 결정할 수 있다."


@pytest.fixture
def bank():
    return bank_for(
        {
            "cpa.911.1": RULE,
            "cpa.911.2": AFTER,
            "cpa.912.1": LIST,
            "cpa.913.0": REF,
            "cpa.921-2.0": TARGET,
        }
    )


@pytest.mark.parametrize(
    "text,result",
    [
        (CLAIM, NO),
        (CLAIM.replace("법원", "검사"), UNKNOWN),
        ("법원은 서면을 제출해서는 아니 된다.", NO),
        ("법원은 원칙적으로 서면을 제출하여야 한다.", YES),
        ("법원은 항상 서면을 제출할 필요는 없다.", UNKNOWN),
        ("법원은 서면을 제출하지 않을 필요는 없다.", UNKNOWN),
        (AFTER.replace("있다.", "있으며,"), YES),
        (AFTER.replace("있다.", "있고,").replace("없다", "있다"), NO),
        (AFTER.split(". ")[1], UNKNOWN),
        (AFTER.replace("기일", "기록"), UNKNOWN),
        (AFTER.replace("이 경우", "다른 경우"), UNKNOWN),
        (REF.replace("제921조의2", "기록절차"), YES),
        (REF.replace("제921조의2", "기록절차").split(". ")[0], UNKNOWN),
        (REF.replace("제921조의2", "기록절차").replace("양쪽", "한쪽"), UNKNOWN),
        (REF.replace("제921조의2", "기록절차").replace("아니하다", "않다"), YES),
        ("법원은 심리절차에서 비용을 산정할 수 없다.", NO),
        ("심리절차에서 법원은 비용을 산정할 수도 있고, 기일을 정할 수도 있다.", YES),
        ("법원은 심리절차에서 기일을 정할 수 있다.", YES),
        ("법원은 심리절차에서 비용을 산정하거나 처벌할 수 있다.", UNKNOWN),
        ("법원은 심리절차에서 벌금을 부과할 수 없다.", UNKNOWN),
        ("법원은 다른 절차에서 기일을 정할 수 있다.", UNKNOWN),
        ("검사는 심리절차에서 기일을 정할 수 있다.", UNKNOWN),
        ("법원은 심리절차에서 기일을 정해야 한다.", UNKNOWN),
    ],
)
def test_scope(bank, text, result):
    assert project(bank, text)[0] == result


def test_reference_needs_both(bank):
    text = REF.replace("제921조의2", "기록절차")
    assert len(project(bank, text)[1][0]["sources"]) == 2
    assert project(bank_for({"cpa.913.0": REF}), text)[0] == UNKNOWN


@pytest.mark.parametrize(
    "prefix,second,text,expected",
    [
        ("", SECOND, AND, YES),
        (CONDITION, CONDITION + SECOND, CONDITION + AND, YES),
        (CONDITION, SECOND, CONDITION + AND, UNKNOWN),
        ("", SECOND.replace("법원은", "검사는"), AND, UNKNOWN),
        ("", SECOND, AND.replace("있고", "있거나"), UNKNOWN),
        ("", SECOND, AND.replace("청구할 수 있다", "청구할 수 없다"), NO),
        ("", SECOND, AND.replace("비용을", "추가로 비용을"), UNKNOWN),
    ],
)
def test_elided_actor_and_condition(prefix, second, text, expected):
    b = bank_for({"cpa.911.1": prefix + FIRST, "cpa.912.1": second})
    verdict, steps = project(b, text)
    assert verdict == expected
    if steps:
        assert len(steps) == 2 and all(s["basis"] == "shared_topic" for s in steps)


def test_no_inference_on_source_disagreement():
    b = bank_for({"cpa.911.1": RULE, "cpa.912.1": CLAIM})
    assert project(b, CLAIM)[0] == "conflict"


def test_verified_holding_guard(monkeypatch):
    unit = SimpleNamespace(
        key="p604753.1", ref="92모21", title="제목", text="본문", status="precedent_review"
    )
    s = "검사는재판의이유만을다투기위하여상소할수있다"
    assert rules.case_projection(unit, s) is None
    row = rules.HOLDINGS[unit.key]
    monkeypatch.setitem(
        rules.HOLDINGS, unit.key, (row[0], fingerprint([unit.title, unit.text]), *row[2:])
    )
    assert rules.case_projection(unit, s).verdict == NO
    assert rules.case_projection(unit, s.replace("있다", "없다")).verdict == YES
    for change in [s.replace("검사", "피고인"), s.replace("만을", "를"), s.replace("이유", "주문")]:
        assert rules.case_projection(unit, change) is None
    unit.status = "pending_review"
    assert rules.case_projection(unit, s) is None


@pytest.mark.parametrize(
    "hold", ["fragment", "compound_review", "case_context", "llm_conflict", "order_review"]
)
def test_prior_veto(bank, hold):
    frame = dict(hold=hold)
    hits = review(bank, CLAIM, frame, [])
    assert not coverage.review(bank, CLAIM, frame, hits, True)
    assert frame["hold"] == hold


def test_compound_guard(bank):
    frame = dict(hold="compound_review")
    text = REF.replace("제921조의2", "기록절차")
    review(bank, text, frame, [])
    assert coverage.review(bank, text, frame, [], True)
    assert frame["diagnosis"]["prior_hold"] == "compound_review"
    assert frame["hold"] is None


def test_llm_veto(bank):
    frame = dict(hold="no_rule", llm={"force": "의무", "terminal_force": "허용"})
    review(bank, CLAIM, frame, [])
    assert not coverage.review(bank, CLAIM, frame, [], True)
    assert coverage.finish(frame, None)["outcome"] == "held"
    assert frame["hold"] == "alignment_conflict"


def test_disabled_year():
    bank = bank_for({"cpa.911.0": RULE}, None)
    frame = dict(hold="no_rule")
    review(bank, CLAIM, frame, [])
    assert not coverage.review(bank, CLAIM, frame, [], True)
    assert frame["diagnosis"]["category"] == "date_review"


def test_probe_accounting_and_privacy(bank):
    row = ["가장 적절하지 않은 것은?", CLAIM, FIRST, SECOND, "새로운 사정으로 달라진다."]
    base = cli.probe([row], 2026, bank=bank, align=True)
    audit = cli.probe([row], 2026, bank=bank, diagnose=True)
    assert audit.pop("diagnostics")["resolved"] == 0 and base == audit
    r = cli.probe([row], 2026, bank=bank, expand=True, authority_trace=True)
    d = r["diagnostics"]
    assert not r["answered"] and d["resolved"] == 1
    assert sum(d["remaining"].values()) == r["units"] - r["proposed"]
    assert d["diagnosed"] == sum(d["initial"].values()) == 4
    assert r["authority_trace"][0]["diagnosis"]["outcome"] == "resolved"
    assert "서면" not in json.dumps(r, ensure_ascii=False)
    with pytest.raises(ValueError):
        cli.probe([row], 2026, expand=True)


def test_context(bank):
    row = ["옳은 것은? 다른 사실관계를 전제로 한다.", CLAIM, FIRST, SECOND, RULE]
    r = cli.probe([row], 2026, raw_paper=True, bank=bank, expand=True, authority_trace=True)
    assert r["diagnostics"]["remaining"] == {"context_review": 4}
    assert not r["proposed"] and all("diagnosis" in t for t in r["authority_trace"])


def test_cli(monkeypatch, capsys, bank):
    monkeypatch.setattr(cli, "authority_index", lambda *args: bank)
    for flag in ("--diagnose", "--expand"):
        monkeypatch.setattr(
            "sys.argv", ["cmd", "analyze", CLAIM, "--year", "2026", "--authorities", "cache", flag]
        )
        cli.main()
        result = json.loads(capsys.readouterr().out)
        assert result["truth"] is (False if flag == "--expand" else None)
        assert result["proposition"]["diagnosis"]["next_check"]


@pytest.mark.parametrize(
    "change,expected",
    [
        ("공개할 수 없다", NO),
        ("공개할 수 있다", YES),
        ("공개해야 한다", UNKNOWN),
        ("복사할 수 있다", UNKNOWN),
        ("기록을 공개할 수 있다", UNKNOWN),
    ],
)
def test_nested_exception(change, expected):
    p = "기록은 공개해야 한다. 단, 신청이 있는 때에는 공개할 수 없다. 단, 동의가 있는 때에는 공개할 수 있다."
    b = bank_for({"cpa.913.0": p})
    h = p.removesuffix("공개할 수 있다.") + change
    assert project(b, h)[0] == expected
    assert project(b, h.replace("신청이", "이의가"))[0] == UNKNOWN
    assert project(b, h.split(". 단,")[-1])[0] == UNKNOWN


def test_related_sources_never_decide(bank):
    f = dict(hold="no_rule", alignment=dict(reason="unresolved"))
    text = "검사는 기일을 신청할 수 있다. 법원은 서면을 제출해야 한다. 전혀 다른 주장이다."
    coverage.review(bank, text, f, [], False)
    assert f["diagnosis"]["review_required"] and "truth" not in f["diagnosis"]


def test_post_review_hold_is_counted(bank):
    frame = dict(hold="no_rule")
    review(bank, CLAIM, frame, [])
    assert coverage.review(bank, CLAIM, frame, [], True)
    frame["hold"] = "nli_review"
    d = coverage.Diagnostics()
    d.add(coverage.finish(frame, None))
    assert d.report()["resolved"] == 0 and sum(d.report()["next_checks"].values()) == 1


def test_key_polarity_and_guards():
    from tools.check_exam_coverage import indirect

    key = "45 형사소송법개론 가" + " 2" * 20
    sample = [(2, 2, "옳은 것은?", True), (3, 2, "옳지 않은 것은?", False)]
    assert indirect(key, "가", sample) == 2
    assert indirect(key, "가", [(1, 1, "옳은 것은?", True)]) == 0
    for bad in (
        sample * 2,
        [(1, 1, "옳은 것을 모두 고르면?", True)],
        [(0, 1, "옳은 것은?", False)],
    ):
        with pytest.raises(ValueError):
            indirect(key, "가", bad)
    for invalid in (key + " 1", key + "\n" + key, key.replace("가", "나")):
        with pytest.raises(ValueError):
            indirect(invalid, "가", sample)
