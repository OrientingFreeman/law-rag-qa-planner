"""Independent slot expectations, scope mutations, cold-paper isolation and CLI."""

from pathlib import Path
import json
import sys

import pytest

from law_rag.reasoning.exam_articles import STATUTES
from law_rag.reasoning.exam_embeddings import verify
from law_rag.reasoning.exam_propositions import analyze
from law_rag.reasoning.exam_structure import infer, extract, registry
from tools.evaluate_choices import main, probe
from tools.exam_holdout import Exclusions, parse_paper


def test_roles_and_nested_negation():
    s = "증인이 정당한 사유 없이 동행을 거부하는 때에는 법원은 피고인에게 통지할 의무가 없다."
    shape = extract(s, spans=True)
    assert shape["actor"] == "법원" and shape["affirmed"] is False and shape["modality"] == "의무"
    assert shape["condition"].startswith("증인이") and shape["action"] == "피고인에게통지"
    assert [x["role"] for x in shape["roles"]] == ["subject", "subject", "recipient"]
    assert "action" not in analyze(s, 2025)[0]["structure"] and not analyze(s, 2025)[1]


@pytest.mark.parametrize("person", ["피고인은", "검사는", "변호인은"])
@pytest.mark.parametrize("topic", ["증인신문", "감정"])
@pytest.mark.parametrize(
    "ending,truth",
    [
        ("하는 것은 허용된다", True),
        ("하지 못한다", False),
        ("할 수 없는 것은 아니다", True),
        ("해서는 안 된다", False),
    ],
)
def test_subset_and_argument_movement(person, topic, ending, truth):
    for text in [f"{person} {topic}에 참여{ending}", f"{topic}에 {person} 참여{ending}"]:
        f, h = analyze(text, 2023)
        assert h[0]["truth"] is truth
        assert f["comparisons"][0]["binding"]["enumerated_member"]
        assert h[0]["references"] == (["163"] if topic == "증인신문" else ["176"])


@pytest.mark.parametrize(
    "text",
    [
        "검사만 증인신문에 참여할 수 있다",
        "피의자는 감정에 참여할 수 있다",
        "검사는 증인신문에 참여할 의무가 있다",
        "검사는 증인신문에만 참여할 수 있다",
        "증인이 동의한 경우에만 피고인은 감정에 참여할 수 있다",
        "법원은 피고인의 동의 없이도 피고인을 소환할 수 있다",
        "피고인은 법원을 소환할 수 있다",
        "변호인은 증인신문에 참여할 수 있고, 사건을 종결할 수 있다",
        "법원은 관할을 조사할 의무가 있다",
        "피고인의 배우자는 피고인의 동의 없이 상소를 취하할 수 있다",
        "피고인은 증인신문에 참여할 수 있다고 가정한다",
        "검사는 피고인이 사망한 때에 공소기각을 할 수 있다",
        "기피사유는 신청한 날부터 72시간 이내에 서면으로 소명해야 한다",
        "법원은 직권으로 관할을 조사하여야 한다. 다만 예외가 있다",
        "법원은 직권으로 관할을 조사해야 하지만 서면으로 소명하지 않아도 된다",
        "피의자는 법원에 구속된 피고인의 보석을 청구할 수 있다",
    ],
)
def test_unlicensed_scope_or_role_is_not_false(text):
    assert not analyze(text, 2025)[1]


@pytest.mark.parametrize(
    "text,truth",
    [
        ("법원이 직권에 의하여 관할을 조사할 의무를 진다", True),
        ("직권에 의해, 법원은 관할을 조사할 필요가 없다", False),
        ("재판장이 공판기일을 지정할 의무가 있다", True),
        ("재판장은 공판기일을 지정할 의무는 없다", False),
        ("기피사유는 신청한 날부터 3일 이내에 서면으로 소명해야 한다", True),
        ("기피사유는 신청한 날부터 5일 이내에 서면으로 소명해야 한다", False),
        ("피고인은 법원에 구속된 피고인의 보석을 청구할 수 있다", True),
        ("피의자의 변호인은 구속된 피의자의 보석을 법원에 청구할 수 있다", False),
        ("피고인의 배우자는 피고인의 명시한 의사에 반하여 피고인을 위하여 상소할 수 있다", False),
        (
            "피고인의 법정대리인은 피고인의 명시적 의사에 반하더라도 피고인을 위하여 상소할 수 있다",
            True,
        ),
        ("피고인이 사망한 때에는 결정으로 공소기각을 해야 한다", True),
        ("피고인이 사망한 때에는 판결로 공소기각을 해야 한다", False),
        ("공소시효가 완성된 때에는 판결로써 면소를 선고하여야 한다", True),
        ("재판장의 허가 없이 피고인은 퇴정할 수 있다", False),
    ],
)
def test_roles(text, truth):
    f, h = analyze(text, 2024)
    assert h and h[0]["truth"] is truth
    assert f["comparisons"][0]["references"]


def test_all_frames_compile_and_signed_endings():
    # Registry consistency, not an independent accuracy estimate.
    assert all(len(v) == 1 for part in registry() for v in part.values())
    for key, b in STATUTES.items():
        front = b.actor + b.condition + b.action
        for suffix, expected in (
            [("해야한다", True), ("할의무가없다", False)]
            if b.mode == "의무"
            else [("할수있다", b.mode == "허용"), ("할수없다", b.mode == "불허")]
        ):
            hit = infer(front + suffix, 2025)[0]
            assert hit["topic"] == key and hit["matched"] is expected, key
            assert infer(front + suffix, b.since - 1)[0]["date_hold"]
            assert infer(front + suffix, None)[0]["date_hold"]


def test_connected_claims_need_both_scopes():
    a = "재심개시의 결정을 할 때에는 결정으로 형의 집행을 정지할 수 있고, "
    b = "피고인이 정식재판을 청구한 사건에 대하여는 약식명령의 형보다 중한 종류의 형을 선고할 수 없다"
    f, h = analyze(a + b, 2024)
    assert h and h[0]["truth"] and len(f["comparisons"]) == 2
    assert not analyze(a + "그렇게 해야 한다", 2024)[1]
    assert not analyze(a + b, 2017)[1]


def test_paper_parser():
    doc = "2025년도 국가공무원 7급 공채 제2차 필기시험 형사소송법 책형 1쪽\n"
    doc += "\n".join(f"{i}. 설명 중 옳은 것은?\n① 첫째 ② 둘째\n③ 셋째 ④ 넷째" for i in range(1, 26))
    assert len(parse_paper(doc, 2025)) == 25
    for bad in [
        doc.replace("3. ", "2. "),
        doc.replace("넷째", "위 ③의 진술"),
        doc.replace("2025", "2024"),
    ]:
        with pytest.raises(ValueError):
            parse_paper(bad, 2025)


def test_partition_and_freeze(monkeypatch):
    monkeypatch.setattr(
        "tools.exam_holdout.records", lambda _: [{"paper": {"subject": "형사소송법"}}]
    )
    monkeypatch.setattr(
        "tools.exam_holdout._review_units",
        lambda _: [("u", "법원은 직권으로 관할을 조사해야 한다.", "export")],
    )
    skip = Exclusions(Path("fake"))
    row = ["옳은 것은?", "피고인은 증인신문에 참여할 수 있다", "보류가", "보류나", "보류다"]
    overlap = [row[0], "법원은직권으로 관할을 조사해야한다", *row[2:]]
    result = probe([row, overlap], 2024, exclusions=skip)
    assert result["excluded_questions"] == 1 and result["excluded_units"] == 4
    assert result["questions"] == 1 and result["answered"] == 1 and result["proposed"] == 1
    assert "보류가" not in str(result)
    assert probe([row, overlap], 2024, exclusions=skip) == result
    assert probe([overlap], 2024, exclusions=skip)["questions"] == 0
    with pytest.raises(ValueError):
        probe([row, row], 2024)


def test_encoder_checksum(tmp_path):
    path = tmp_path / "tokenizer.json"
    path.write_text("{}")
    with pytest.raises(ValueError):
        verify(path, path.name)


def test_analyze_cli(monkeypatch, capsys):
    monkeypatch.setattr(
        sys, "argv", ["prog", "analyze", "변호인은 감정에 참여할 수 있다", "--year", "2025"]
    )
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["truth"] is True and result["proposition"]["structure"]["action"] == "감정에참여"


def test_action_span_excludes_moved_subject():
    for wording in ["변호인은 증인신문에", "증인신문에 변호인은"]:
        shape = extract(wording + " 참여할 수 없다", spans=True)
        assert shape["action"] == "증인신문에참여" and shape["actor"] == "변호인"
        assert shape["modality"] == "허용" and not shape["affirmed"]


def test_old_paper_layout():
    doc = "2022년도 국가공무원 7급 공채 제2차 필기시험 형사소송법 나 책형 1 쪽\n"
    doc += "\n".join(
        f"문 {i}. 옳은 것은? (다툼이 있는 경우 판례에 의함)\n① 가 ② 나 ③ 다 ④ 라"
        for i in range(1, 26)
    )
    assert parse_paper(doc, 2022)[0][0] == "옳은 것은?"
