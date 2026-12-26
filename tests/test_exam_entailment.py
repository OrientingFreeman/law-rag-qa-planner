"""Check direction, scope, no neural promotion and answer-free evaluation."""

import json
import sys
from types import SimpleNamespace

import pytest

from law_rag.reasoning import exam_entailment as nli
from law_rag.reasoning.exam_entailment import YES, UNKNOWN, NO
from law_rag.reasoning.exam_nli_audit import audit, examples, training_pairs
from law_rag.reasoning.exam_nli_model import KoreanNLI
from law_rag.reasoning.exam_propositions import analyze
from tools import evaluate_choices as cli
from tools.exam_holdout import parse_paper

CLAIM = "검사는 감정에 참여하는 것이 금지된다."


@pytest.mark.parametrize("group,pair,label", list(examples()))
def test_contrasts(group, pair, label):
    result = nli.judge(*pair)
    assert result["relation"] == label, group
    assert result["review_required"] and result["model"] is None


@pytest.mark.parametrize(
    "premise,hypothesis,label",
    [
        ("허가는 개인열람의 필요조건이다.", "개인열람이 있으면 허가가 있다.", YES),
        ("동의는 공개의 필요조건이다.", "동의는 공개의 필요조건이 아니다.", NO),
        ("공개가 있으면 동의가 있다.", "동의는 공개의 충분조건이 아니다.", UNKNOWN),
        ("공개가 있으면 동의가 있다.", "동의는 공개의 필요충분조건이 아니다.", UNKNOWN),
        ("동의는 공개의 필요조건이 아니다.", "동의는 공개의 필요충분조건이다.", NO),
        ("동의는 공개의 필요충분조건이 아니다.", "동의는 공개의 필요조건이다.", UNKNOWN),
        ("동의는 공개의 필요조건이 아니다.", "동의는 공개의 필요조건이 아니다.", YES),
        ("법원은 소환할 수 있다.", "법원은 소환할 의무가 없다.", UNKNOWN),
        ("법원은 소환할 수 없다.", "법원은 소환할 의무가 없다.", YES),
        ("법원은 소환할 의무가 없다.", "법원은 소환할 수 있다.", UNKNOWN),
        ("법원은 소환할 수 있다.", "법원은 소환할 수 있다. 다만 예외가 있다.", UNKNOWN),
        ("법원은 신청이 있는 경우에만 심문할 수 있다.", "법원은 심문할 수 있다.", UNKNOWN),
        ("판사는 11주일 이내에 통지해야 한다.", "판사는 17일 이내에 통지해야 한다.", UNKNOWN),
        (
            "검사는 감정에 참여할 수 있다.",
            "검사는 감정에 참여할 수 있다고 주장할 수 있다.",
            UNKNOWN,
        ),
    ],
)
def test_direction(premise, hypothesis, label):
    assert nli.symbolic(premise, hypothesis)[0] == label


def test_training_is_disjoint():
    training = {p for p, _ in training_pairs()}
    assert training and not any(p in training for _, p, _ in examples())
    report = audit()
    assert report["runs"]["rules"]["correct_decisive"] == 36
    assert report["runs"]["rules"]["matched"] == report["authored_pairs"] == 57
    assert report["synthetic_training_pairs"] == 0


def test_statute_gate():
    f, h = analyze(CLAIM, 2026)
    assert f["method"] == "entailment" and h[0]["truth"] is False
    (row,) = f["comparisons"]
    assert row["topic"] == "cpa.176.1" and row["relation"] == NO
    assert row["binding"]["enumerated_member"] and row["paragraph"] == 1
    for year in (None, 2012, 2027):
        assert not nli.ground(CLAIM, year)
    for term in ("피의자는", "검사는 항상", "검사는 허가 없이"):
        assert not nli.ground(CLAIM.replace("검사는", term), 2026)
    assert not nli.ground("검사는 감정에 참여해야 한다.", 2026)
    assert not nli.ground("검사는 감정에 참여할 의무가 없다.", 2026)
    for key in nli.STATUTES:
        text = nli.statement(key)
        assert nli.symbolic(text, text)[0] == YES


class Fixed:
    def __init__(self, label):
        self.label = label

    def predict(self, pairs):
        return [dict(label=self.label, hold=None if self.label else "length") for _ in pairs]


@pytest.mark.parametrize(
    "label,basis",
    [
        (YES, "model_disagrees"),
        (UNKNOWN, "model_disagrees"),
        (None, "model_unavailable"),
        (NO, "agreement"),
    ],
)
def test_model_can_only_abstain(label, basis):
    frame, hits = analyze(CLAIM, 2026)
    check, decisions = nli.review(CLAIM, 2026, frame, hits, Fixed(label))
    assert check["basis"] == basis and bool(decisions) == (label == NO)
    assert not hits[0]["truth"]
    assert (
        nli.judge("A는 신청할 수 있다.", "B는 신청할 수 있다.", Fixed(label))["relation"] == UNKNOWN
    )


def test_retrieved_alone_never_scores():
    frame = dict(hold="no_rule", comparisons=[], suggestions=[dict(topic="cpa.176.1")])
    check, hits = nli.review(CLAIM, 2026, frame, [], Fixed(NO))
    assert not hits and not check["checked"] and check["candidate"]["relation"] == NO
    assert not nli.review(CLAIM, 2012, frame, [], Fixed(NO))[0].get("candidate")


def test_hash_gate_and_never_cut_end_of_sentence(tmp_path):
    (tmp_path / "config.json").write_text("{}")
    with pytest.raises(ValueError, match="unexpected config"):
        KoreanNLI(tmp_path)
    m = KoreanNLI.__new__(KoreanNLI)
    m.torch = None
    m.limit = 3
    m.tokenizer = SimpleNamespace(encode=lambda a, b: SimpleNamespace(ids=[1, 2, 3, 4]))
    assert m.predict([("가", "나"), ("가" * 4097, "나")]) == [dict(label=None, hold="length")] * 2


def test_raw_paper_holds_narrative_and_retains_denominator():
    doc = "2026년도 국가공무원 7급 공개경쟁채용 제2차시험 형사소송법 나 책형 1쪽\n"
    doc += "\n".join(
        f"{i}. 옳은 것은? 사건을 심리하였다.\n① {CLAIM} ② 둘째 ③ 셋째 ④ 넷째" for i in range(1, 26)
    )
    row = parse_paper(doc, 2026)[0]
    report = cli.probe([row], 2026, raw_paper=True, nli=Fixed(NO))
    assert report["holds"] == {"case_context": 4} and report["units"] == 4
    assert report["answered"] == report["proposed"] == 0
    assert report["model_review"] == {"skipped": 4}
    with pytest.raises(ValueError, match="ordered"):
        cli.probe([row], 2026)
    with pytest.raises(ValueError, match="ordered"):
        cli.probe([["옳은 것은? ㄴ. 불완전하다.", *row[1:]]], 2026, raw_paper=True)


def test_cli(monkeypatch, capsys):
    monkeypatch.setattr(
        sys, "argv", ["lc", "nli", "동의는 공개의 필요조건이다.", "동의가 없으면 공개가 없다."]
    )
    cli.main()
    assert json.loads(capsys.readouterr().out)["relation"] == YES
    monkeypatch.setattr(cli, "KoreanNLI", lambda path: Fixed(YES))
    monkeypatch.setattr(
        sys, "argv", ["lc", "analyze", CLAIM, "--year", "2026", "--nli-dir", "unused"]
    )
    cli.main()
    result = json.loads(capsys.readouterr().out)
    assert result["truth"] is None and result["proposition"]["hold"] == "nli_review"
    assert result["proposition"]["nli_review"]["veto"]
    with pytest.raises(ValueError):
        nli.judge("", " ")


def test_unknown_token_is_not_padding():
    torch = pytest.importorskip("torch")

    def classify(input_ids, attention_mask):
        assert attention_mask.tolist() == [[True, True, True], [True, False, False]]
        return SimpleNamespace(logits=torch.tensor([[1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]))

    classify.config = SimpleNamespace(pad_token_id=1)
    m = KoreanNLI.__new__(KoreanNLI)
    m.torch = torch
    m.limit = 3
    m.tokenizer = SimpleNamespace(encode=lambda a, b: SimpleNamespace(ids=a))
    m.model = classify
    rows = m.predict([([2, 1, 3], ""), ([2], "")])
    assert [r["label"] for r in rows] == [YES, NO]
