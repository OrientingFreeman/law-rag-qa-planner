"""Synthetic contrasts and integration checks. No live downloads or exam keys."""

from types import SimpleNamespace
import json
import pytest

from law_rag.reasoning.exam_authorities import AuthorityIndex
from law_rag.reasoning.exam_entailment import YES, NO, UNKNOWN
from law_rag.reasoning.exam_evidence_frames import statutory, holding_rule, provision_rule
from law_rag.reasoning.exam_requirement_alignment import compare_fields, infer, review
from tools import evaluate_choices as cli
from tools.check_exam_requirements import score

PERIOD = "신청기간은 고지를 받은 날부터 12일이다."
GRANT = "법원은 신청이 있는 때에는 심사기록을 공개할 수 있다."
EXCEPTION = "신청은 이유를 기재한 서면으로 하여야 한다. 단, 심문기일에서는 구술로써 할 수 있다."


def law(key, day, texts):
    return dict(
        id=key,
        day=day,
        rows={k: dict(text=v, items=False, title="심사", caution=False) for k, v in texts.items()},
    )


def make(texts, year=2026):
    return AuthorityIndex({"l90001": law("l90001", "2022-01-01", texts)}, year)


@pytest.fixture
def bank():
    return make(
        {
            "cpa.888.1": PERIOD,
            "cpa.889.1": GRANT,
            "cpa.889.2": "전항의 경우에는 추가 비용을 청구할 수 있다.",
            "cpa.890.0": EXCEPTION,
            "cpa.891.0": "검사는 검사기록을 작성해야 한다.",
        }
    )


@pytest.mark.parametrize(
    "left,right,basis,verdict",
    [
        (PERIOD, PERIOD.replace("날부터", "날로부터"), "equivalent", YES),
        (PERIOD, PERIOD.replace("12일", "10일"), "duration", NO),
        ("법원은 회신해야 한다.", "법원은 회신하지 않아도 된다.", "modality", NO),
        ("법원은 회신해야 한다.", "법원은 회신할 수 있다.", "modality", YES),
        ("법원은 회신할 수 있다.", "법원은 회신해야 한다.", "modality", UNKNOWN),
        ("법원은 회신할 수 있다.", "법원은 회신할 수 없다.", "modality", NO),
        (
            "피고인 또는 피의자는 기록을 보존할 수 있다.",
            "피의자는 기록을 보존할 수 있다.",
            "listed_actor",
            YES,
        ),
        (
            "검사 또는 피고인은 기록을 보존할 수 있다.",
            "피고인은 기록을 보존할 수 없다.",
            "listed_actor",
            NO,
        ),
        (
            "기록은 선고와 동시에 제출해야 한다.",
            "기록은 선고 후 5일 이내에 제출해야 한다.",
            "filing_time",
            NO,
        ),
        (
            "결정은 신청청구에 의한 판결이 있는 때에는 효력을 잃는다.",
            "결정은 신청청구가 있는 때에 효력을 잃는다.",
            "effective_event",
            NO,
        ),
    ],
)
def test_directional_rules(left, right, basis, verdict):
    p = statutory(left, right)
    assert (p.basis, p.verdict) == (basis, verdict)


@pytest.mark.parametrize(
    "left,right",
    [
        (PERIOD, PERIOD.replace("고지", "송달")),
        (PERIOD, PERIOD.replace("12일", "12개월")),
        (PERIOD, PERIOD.replace("12일", "12일 이내")),
        (GRANT, GRANT.replace("법원은", "검사는")),
        (GRANT, GRANT.replace("신청이 있는 때에는", "")),
        (GRANT, GRANT.replace("신청이 있는", "신청이 없는")),
        (GRANT, GRANT.replace("있는 때에는", "있는 때에만")),
        (GRANT, GRANT.replace("할 수 있다", "하여야 하고 공개하지 않아도 된다")),
        ("검사는 심사기록을 열람할 수 있다.", "검사 또는 피고인은 심사기록을 열람할 수 있다."),
        ("검사 또는 피고인은 기록을 열람할 수 있다.", "피의자는 기록을 열람할 수 없다."),
        (
            "법원은 고지와 동시에 기록을 제출해야 한다.",
            "법원은 선고 후 2일 이내에 기록을 제출해야 한다.",
        ),
        ("징역 3년 이상인 사람은 출석해야 한다.", "징역 5년 이상인 사람은 출석해야 한다."),
        ("공판기일은 2일 이내에 정할 수 있다.", "공판기일은 3일 이내에 정할 수 있다."),
        ("전항의 경우에는 청구할 수 있다.", "전항의 경우에는 청구할 수 없다."),
    ],
)
def test_not_a_contradiction(left, right):
    assert statutory(left, right) is None


def test_slot_diagnostics():
    delta = compare_fields(GRANT, "검사는 심사기록을 공개할 수 없다.")
    assert delta["condition"]["change"] == "missing"
    assert delta["actor"]["change"] == "different" and delta["force"]["claim"] == "금지"
    assert compare_fields(PERIOD, PERIOD.replace("12", "15"))["quantities"]["change"] == "different"
    assert (
        compare_fields(EXCEPTION, "신청은 구술로 할 수 있다.")["exception"]["change"] == "missing"
    )


@pytest.mark.parametrize(
    "claim,expected",
    [
        ("신청은 언제든 구술로 할 수 있다.", NO),
        ("신청은 심문기일에서는 구술로 할 수 있다.", YES),
        ("신청은 심문기일에서는 구술로 할 수 없다.", NO),
        ("신청은 구술로 할 수 있다.", UNKNOWN),
        ("신청은 공판정에서는 구술로 할 수 있다.", UNKNOWN),
        ("신청은 언제든 구술로 할 수 있다고 가정한다.", UNKNOWN),
    ],
)
def test_explicit_exception(bank, claim, expected):
    assert infer(bank, claim)["relation"] == expected


def test_join_requires_adjacent_provision_and_both_proofs(bank):
    body = GRANT[:-2] + "고, 이외에 추가 비용을 청구할 수 없다."
    report = infer(bank, body)
    assert report["operator"] == "all" and report["relation"] == NO
    assert [s["verdict"] for s in report["steps"]] == [YES, NO]
    assert len(report["steps"][-1]["sources"]) == 2
    assert infer(bank, body.replace("추가 비용", "재판 비용"))["relation"] == UNKNOWN
    assert infer(bank, "이외에 추가 비용을 청구할 수 없다.")["relation"] == UNKNOWN
    assert (
        infer(make({"cpa.901.1": GRANT, "cpa.902.2": bank.units["cpa.889.2"].text}), body)[
            "relation"
        ]
        == UNKNOWN
    )


def test_independent_conjunction_and_partial():
    x = "검사는 심문기록을 작성해야 한다."
    y = "법원은 공개기록을 보관할 수 있다."
    bank = make({"cpa.888.1": x, "cpa.891.1": y})
    assert infer(bank, x + " 그리고 " + y)["relation"] == YES
    assert infer(bank, x + " 또는 " + y)["relation"] == UNKNOWN
    assert infer(bank, x + " 그리고 " + y.replace("보관", "폐기"))["reason"] == "partial"


def test_conflicting_authorities():
    claim = "법원은 심문기록을 공개할 수 있다."
    bank = make({"cpa.890.1": claim, "cpa.891.1": claim.replace("있다", "없다")})
    report = infer(bank, claim)
    assert report["reason"] == "conflict" and report["relation"] == UNKNOWN
    frame = {"hold": None}
    assert not review(bank, claim, frame, [{"truth": True}])
    assert frame["hold"] == "alignment_conflict"


def test_version_window():
    k = "cpa.888.1"
    docs = {
        "l90001": law("l90001", "2012-01-01", {k: PERIOD.replace("12", "13")}),
        "l90002": law("l90002", "2025-09-01", {k: PERIOD}),
        "l90003": law("l90003", "2026-10-02", {k: PERIOD}),
    }
    assert infer(AuthorityIndex(docs, 2025), PERIOD)["relation"] == UNKNOWN
    assert infer(AuthorityIndex(docs, 2026), PERIOD)["relation"] == YES
    docs["l90003"]["rows"][k]["caution"] = True
    assert infer(AuthorityIndex(docs, 2026), PERIOD)["relation"] == UNKNOWN
    for year in [2012, None, 2027]:
        assert infer(AuthorityIndex(docs, year), PERIOD)["reason"] == "date_review"


def test_cross_reference_requires_both_sources():
    u = SimpleNamespace(
        key="cpa.250.0", text="시험범죄에 대해서는 무거운 형에 의하여 제249조를 적용한다."
    )
    t = "시험범죄에 대해서는 가벼운 형에 의하여 공소시효를 결정한다."
    assert provision_rule(u, t, {}) == (None, [])
    table = SimpleNamespace(text="공소시효는 다음 기간의 경과로 완성한다.")
    proof, links = provision_rule(u, t, {"cpa.249.1": table})
    assert proof.verdict == NO and links == [table]


def test_reviewed_holding_requires_role_and_scope():
    text = (
        "긴급체포의 요건을 갖추었는지 여부는 당시의 상황으로 판단하여야 하고, 이에 관한 검사나 사법경찰관 등 수사주체의 판단에는 "
        "상당한 재량의 여지가 있다고 할 것이나, 판단이 현저히 불합리한 경우에는 그 체포는 위법한 체포라 할 것이다."
    )
    unit = SimpleNamespace(status="precedent_review", key="p191889.1", ref="2002모81", text=text)
    claim = "긴급체포의 요건을 갖추었는지 여부에 관한 검사 또는 사법경찰관의 판단에는 재량의 여지가 전혀 없다."
    assert holding_rule(unit, claim).verdict == NO
    assert holding_rule(unit, claim.replace("검사", "판사")) is None
    assert holding_rule(unit, claim.replace("긴급체포", "현행범체포")) is None
    unit.status = "pending_review"
    assert holding_rule(unit, claim) is None


def test_context_conflict_and_prior_holds(bank):
    t = PERIOD.replace("12", "10")
    for hold in ["fragment", "compound_review", "reference_review", "llm_conflict"]:
        assert not review(bank, t, dict(hold=hold), [])
    assert not review(bank, t, dict(hold="no_rule"), [], context="사건 지문")
    assert not review(bank, t, dict(hold="no_rule"), [], allow=False)
    frame = dict(hold="no_rule", llm=dict(force="금지", terminal_force="허용"))
    assert not review(bank, t, frame, []) and frame["hold"] == "alignment_conflict"
    assert not review(bank, t, dict(hold=None), [dict(truth=True)])


def test_probe_and_trace(bank):
    row = ["가장 적절한 것은?", PERIOD] + [PERIOD.replace("12", n) for n in ("7", "8", "9")]
    log = []
    result = cli.probe(
        [row], 2026, bank=bank, align=True, authority_trace=True, on_frozen=log.extend
    )
    assert log == [(1, 1)] and result["answered"] == 1
    assert result["authority_trace"][-1]["alignment"]["steps"][0]["basis"] == "duration"
    assert "신청기간" not in json.dumps(result, ensure_ascii=False)
    assert "alignment_review" not in cli.probe([row], 2026, bank=bank)
    row[-1] = "확인되지 않은 문장이다."
    assert not cli.probe([row], 2026, bank=bank, align=True)["answered"]
    with pytest.raises(ValueError):
        cli.probe([row], 2026, align=True)


def test_cli(bank, monkeypatch, capsys):
    monkeypatch.setattr(cli, "authority_index", lambda *args: bank)
    monkeypatch.setattr(
        "sys.argv",
        [
            "eval",
            "analyze",
            PERIOD.replace("12", "10"),
            "--year",
            "2026",
            "--authorities",
            "cache",
            "--align",
        ],
    )
    cli.main()
    result = json.loads(capsys.readouterr().out)
    assert result["truth"] is False and result["proposition"]["method"] == "requirement_alignment"
    assert result["review_required"]


def test_strict_key():
    key = "51 형사소송법 9급" + " 2" * 25
    stems = ["가장 적절하지 않은 것은"] * 25
    assert score(key, [(4, 2)], [("probe-4:2", False)], stems)["consistent"] == 1
    for invalid in (key + "\n" + key, key.replace("9급", "7급"), key + " 1", key[:-2]):
        with pytest.raises(ValueError):
            score(invalid, [], [], stems)
    with pytest.raises(ValueError):
        score(key, [(4, 2), (4, 3)], [], stems)


@pytest.mark.parametrize(
    "event,expected",
    [
        ("정식재판을 청구한 때에", NO),
        ("정식재판의 청구가 있는 때에", NO),
        ("정식재판 청구에 따른 판결이 있는 때에", YES),
        ("정식재판이 진행 중인 때에", UNKNOWN),
        ("정식재판의 청구를 취하한 때에", UNKNOWN),
    ],
)
def test_request_does_not_imply_judgment(event, expected):
    bank = make(
        {"cpa.456.0": "약식명령은 정식재판의 청구에 의한 판결이 있는 때에는 그 효력을 잃는다."}
    )
    result = infer(bank, f"약식명령은 {event} 효력을 잃는다.")
    assert result["relation"] == expected
