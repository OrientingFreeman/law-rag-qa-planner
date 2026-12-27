"""No network or answer sheet. Synthetic sources and contrastive claims."""

from dataclasses import replace
import json
import pytest
from law_rag.reasoning.exam_authorities import AuthorityIndex
from law_rag.reasoning.exam_entailment import YES, NO
from law_rag.reasoning.exam_issue_search import discover, links, issues
from law_rag.reasoning.exam_issue_inference import infer, review, clauses
from tools import evaluate_choices as cli

FIRST = "법원은 심리기록을 공개할 수 있다."
SECOND = "검사는 구두신청을 접수해야 한다."
THIRD = "재판장은 추가자료를 요구할 수 없다."
JUDGES = "공판준비기일에는 검사 및 변호인이 출석하여야 한다."
OPTION = "법원은 필요하다고 인정하는 때에는 피고인을 소환할 수 있으며, 피고인은 법원의 소환이 없는 때에도 공판준비기일에 출석할 수 있다."
CLAIM = "공판준비기일에는 피고인의 출석이 필수적인 요건이 아니다."
DOCS = {
    "cpa.266-6.1": "검사, 피고인 또는 변호인은 법률상ㆍ사실상 주장의 요지 및 입증취지 등이 기재된 서면을 법원에 제출할 수 있다.",
    "cpa.266-6.2": "재판장은 검사, 피고인 또는 변호인에 대하여 제1항에 따른 서면의 제출을 명할 수 있다.",
    "cpa.266-6.4": "재판장은 검사, 피고인 또는 변호인에게 공소장 등 법원에 제출된 서면에 대한 설명을 요구하거나 그 밖에 공판준비에 필요한 명령을 할 수 있다.",
}
PAIR = "재판장은 검사, 피고인 또는 변호인에게 법률상ㆍ사실상 주장의 요지 및 입증취지 등이 기재된 서면의 제출을 명할 수 있고, 제출된 서면에 대한 설명을 요구할 수 있다."


def make(texts, year=2026):
    rows = {k: dict(title="검토", text=t, items=False, caution=False) for k, t in texts.items()}
    return AuthorityIndex({"l90001": dict(day="2022-01-01", id="l90001", rows=rows)}, year)


@pytest.fixture
def bank():
    return make(
        {
            "cpa.911.1": FIRST,
            "cpa.911.2": SECOND,
            "cpa.912.0": THIRD,
            "cpa.266-8.1": JUDGES,
            "cpa.266-8.5": OPTION,
            **DOCS,
        }
    )


def judge(bank, text):
    return infer(bank, text, discover(bank, text))


@pytest.mark.parametrize(
    "text,title",
    [
        ("기소 내용을 수정하려면", "공소장변경"),
        ("영장실질심사", "영장심사"),
        ("재판준비 중 서면의 제출", "공판준비"),
        ("형량을 높일 수 있는가", "형종변경"),
        ("기억을 환기하기 위한 재생", "탄핵증거"),
        ("증거를 미리 확보", "증거보전"),
        ("기록공개를 청구", "증거개시"),
        ("법관을 배제", "제척"),
    ],
)
def test_topic(text, title):
    assert title in dict(issues(text))


def test_retrieval_only(bank):
    result = discover(bank, "공판준비기일에는 증인이 반드시 나와야 한다.")
    assert any("issue" in entry["via"] for entry in result.report["ranked"])
    assert "truth" not in result.report
    assert judge(bank, "공판준비기일에는 증인이 반드시 나와야 한다.")[0] not in {YES, NO}


def test_rank_is_stable_and_bounded(bank):
    text = PAIR + " 다른 문서의 전송과 항소심 증거신청에 관한 사항이다."
    a = discover(bank, text)
    assert a.report == discover(bank, text).report
    assert a.report["retry"] and a.report["after"] >= a.report["before"]
    assert a.report["pool_size"] <= 128 and len(a.ranked) == 8
    assert len(set(u.key for u in a.pool)) == len(a.pool)
    assert sum(t["new_terms"] for t in a.report["ranked"]) == a.report["after"]
    assert "주장내용" not in json.dumps(a.report, ensure_ascii=False)


@pytest.mark.parametrize("text,n", [("", 5), ("  ", 8), ("아" * 1501, 8), (FIRST, 26), (FIRST, 0)])
def test_invalid_limits(bank, text, n):
    with pytest.raises(ValueError):
        discover(bank, text, n)


def test_reference_graph(bank):
    u = bank.units["cpa.266-6.2"]
    assert ("cpa.266-6.1", "paragraph") in list(links(bank, u))
    assert ("cpa.911.2", "article") in list(links(bank, replace(u, text="제911조제2항과 같다.")))
    assert ("cpa.911.2", "article") not in list(
        links(bank, replace(u, text="「민법」 제911조제2항을 준용한다."))
    )
    d = discover(bank, "형사소송법 제266조의6제2항의 규정", 8)
    assert "explicit" in d.paths[u.key]["via"]


@pytest.mark.parametrize(
    "text,want",
    [
        (FIRST + SECOND + THIRD, YES),
        (FIRST + SECOND + THIRD.replace("없다", "있다"), NO),
        (FIRST.replace("있다.", "있고,") + SECOND, YES),
        (FIRST + SECOND.replace("해야 한다.", "해야 하고,") + THIRD, YES),
        (FIRST + "명확하지 않은 부분이다.", "partial"),
        (FIRST + "다만 그 밖의 경우를 제외한다.", "unsupported"),
        ("‘" + FIRST + "’라고 주장한다.", "unsupported"),
        (FIRST * 5, "unsupported"),
        (FIRST + "이 경우 " + SECOND, "partial"),
        (PAIR, YES),
        (PAIR.replace("명할 수 있고", "명할 수 없고"), "partial"),
        (PAIR.replace("재판장", "변호인"), "unresolved"),
        (CLAIM, YES),
        (CLAIM.replace("이 아니다", "이다"), NO),
        (CLAIM.replace("피고인", "증인"), "unresolved"),
        (CLAIM.replace("피고인", "소환된 피고인"), "unresolved"),
    ],
)
def test_full_scope(bank, text, want):
    value, steps = judge(bank, text)
    assert value == want
    if value in (YES, NO):
        assert len(steps) == len(clauses(text))
        assert all(s["sources"] for s in steps)


@pytest.mark.parametrize("missing", list(DOCS))
def test_missing_link(missing):
    b = make({k: v for k, v in DOCS.items() if k != missing})
    assert judge(b, PAIR)[0] not in {YES, NO}


@pytest.mark.parametrize(
    "field,value",
    [
        ("status", "date_review"),
        ("status", "annotation_review"),
        ("source", "l90007"),
        ("day", "2022-02-02"),
        ("text", "피고인은 출석하여야 한다."),
    ],
)
def test_wrong_version_or_scope(bank, field, value):
    d = discover(bank, CLAIM)
    d.pool = [replace(u, **{field: value}) if u.key == "cpa.266-8.5" else u for u in d.pool]
    assert infer(bank, CLAIM, d)[0] not in {YES, NO}


def test_conflicting_evidence():
    b = make({"cpa.911.1": FIRST, "cpa.911.2": FIRST.replace("있다", "없다"), "cpa.912.0": SECOND})
    assert judge(b, FIRST + SECOND)[0] == "conflict"


@pytest.mark.parametrize(
    "reason", ["context_review", "input_review", "conflict", "date_review", "protected_hold"]
)
def test_earlier_blockers(bank, reason):
    frame = dict(hold="no_rule", alignment={"reason": reason})
    assert review(bank, CLAIM, frame, []) == [] and "discovery" not in frame


def test_model_disagreement(bank):
    frame = dict(
        hold="no_rule",
        alignment=dict(reason="unresolved"),
        authority=dict(reason="retrieval_only"),
        diagnosis={},
        llm=dict(reason="force_conflict"),
    )
    assert not review(bank, CLAIM, frame, []) and frame["hold"] == "alignment_conflict"


def test_probe(bank):
    row = ["옳은 것은?", CLAIM, "정당한 이유가 있다.", FIRST, SECOND]
    prior = cli.probe([row], 2026, bank=bank, expand=True)
    result = cli.probe([row], 2026, bank=bank, discover=True, authority_trace=True)
    assert "discovery" not in prior and not result["answered"]
    assert result["discovery"]["combined"] == 1
    trace = result["authority_trace"][0]["discovery"]
    assert len(trace["proofs"][0]["sources"]) == 2 and trace["support_paths"]
    assert "소환할" not in json.dumps(result, ensure_ascii=False)
    with pytest.raises(ValueError):
        cli.probe([row], 2026, discover=True)


@pytest.mark.parametrize("mode", ["analyze", "search"])
def test_cli(bank, monkeypatch, capsys, mode):
    monkeypatch.setattr(cli, "authority_index", lambda *args: bank)
    monkeypatch.setattr(
        "sys.argv", ["eval", mode, CLAIM, "--year", "2026", "--authorities", "cache", "--discover"]
    )
    cli.main()
    result = json.loads(capsys.readouterr().out)
    if mode == "search":
        assert result["discovered_sources"] and "truth" not in result
    else:
        assert result["truth"] and result["proposition"]["discovery"]["outcome"] == "resolved"
