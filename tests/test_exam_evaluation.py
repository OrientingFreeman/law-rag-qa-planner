import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pytest

from law_rag.reasoning.exam_evaluation import digest, impact, predict, source_digest, summarize
from law_rag.reasoning.exam_rules import arguments
from law_rag.reasoning.integrated_choices import suggest
from tools.evaluate_choices import grade, main

ROOT = Path(__file__).resolve().parents[1]
POS = "반의사불벌죄에서 공범 사이에 고소불가분의 원칙이 적용되지 않는다."
NEG = POS.replace("적용되지 않는다", "적용된다")
C = dict(
    schema="legal_choices.concept.v1",
    version="lc-topic-1",
    primary=True,
    ready=True,
    release="r",
    question_id="q",
    paper_id="p",
    subject="형사소송법",
    concept_id="pmix",
)


def question(first=NEG):
    bodies = [first, "증거동의와 탄핵증거", "임의수사와 영장", "문항 비공개"]
    return dict(
        schema="legal_choices.retrieval.v1",
        release="r",
        question_id="q",
        paper=dict(id="p", subject="형사소송법", year=2026),
        as_of=None,
        stem="다음 중 옳지 않은 것은?",
        passage="",
        extra="",
        options=[dict(position=n, body=b) for n, b in enumerate(bodies, 1)],
        units=[
            dict(id=f"q:option:{n}", label=str(n), kind="option", body=b)
            for n, b in enumerate(bodies, 1)
        ],
    )


def note(q, i, value):
    return dict(
        source_digest=source_digest(q),
        unit_id=q["units"][i]["id"],
        truth=value,
        references=["233"],
        reason="임시 검토",
    )


def row(q, notes=None):
    return predict([q], [C], notes)["questions"][0]


@pytest.mark.parametrize(
    "text", ["공범의 항소", "임의로 동의하였다", "어제의 통화", "위", "변호인", "증거가 있다"]
)
def test_weak_signals(text):
    assert not arguments(text)
    assert "supplement" not in suggest(text, "", "pmix", None)["modules"]


def test_supplement_is_review_only():
    d = suggest("배심원의 평결", "", "pmix", "2026-12-23")
    assert d["order"] == ["supplement"] and d["date_review"]
    assert "jury-46" in d["reference_modules"]
    assert (
        "supplement" not in suggest("제310조의2 전문법칙과 배심원", "", "hearsay", None)["modules"]
    )
    text = "공판절차를 진행한 법원의 실체 판단"
    assert not suggest(text, "", "pmix", None)["order"]
    s = suggest(text, "", "pmix", None, passage="약식명령 청구와 별도 공판절차 회부")
    assert s["modules"]["supplement"]["trigger"] == "context"


@pytest.mark.parametrize("hours,expected", [(24, True), (48, False)])
def test_hours(hours, expected):
    phrase = f"긴급체포된 자의 물건을 긴급히 압수할 필요가 있는 경우에는 체포한 때부터 {hours}시간 이내에 한하여 영장 없이 압수·수색 또는 검증을 할 수 있다."
    assert arguments(phrase)[0]["truth"] is expected
    assert arguments(phrase + " 다만 예외가 있다.") == []


def test_order_polarity_and_privacy():
    q = question()
    assert row(q)["prediction"] == 1
    assert "문항 비공개" not in str(row(q))
    q["stem"] = "옳은 것은?"
    assert row(q)["prediction"] is None
    assert row(dict(question(POS), stem=q["stem"]))["prediction"] == 1
    q = question()
    q["options"][1]["body"] = q["units"][1]["body"] = NEG
    assert row(q)["status"] == "multiple_candidates"
    assert row(dict(q, passage="다음 상황"))["status"] == "context_review"
    assert row(dict(q, stem="해당하는 것은?"))["status"] == "unsupported_stem"


def test_fragment_blocks_entire_question():
    q = question()
    q["options"][3]["body"] = q["units"][3]["body"] = "위"
    result = row(q)
    assert result["status"] == "fragment" and result["prediction"] is None
    assert result["units"][3]["truth"] is None


@pytest.mark.parametrize("field", ["answer", "key", "truth", "proposed_answer"])
def test_forbid_key_leakage(field):
    q = question()
    q["options"][0][field] = 1
    with pytest.raises(ValueError, match="answer-bearing"):
        row(q)


def test_retains_conflicting_arguments():
    q = question()
    result = row(q, dict(release="r", claims=[note(q, 0, True)]))
    assert result["prediction"] is None and result["status"] == "conflict"
    assert len(result["units"][0]["arguments"]) == 2
    assert result["units"][0]["truth"] is None


@pytest.mark.parametrize(
    "change",
    [
        dict(source_digest="bad"),
        dict(unit_id="x"),
        dict(truth=1),
        dict(references=[]),
        dict(reason=" "),
    ],
)
def test_reject_untraceable_annotations(change):
    q = question()
    with pytest.raises(ValueError):
        row(q, dict(release="r", claims=[dict(note(q, 0, True), **change)]))


def test_combination_requires_all_statements():
    q = question()
    q["stem"] = "옳은 것만을 모두 고르면?"
    q["units"] = [
        dict(id="q:statement:" + k, label=k, kind="statement", body=b)
        for k, b in zip("ㄱㄴㄷ", [NEG, POS, "기타 진술"])
    ]
    q["options"] = [
        dict(position=i, body=b) for i, b in enumerate(["ㄱ", "ㄴ", "ㄴ, ㄷ", "ㄱ, ㄷ"], 1)
    ]
    assert row(q)["status"] == "incomplete_combination"
    notes = dict(release="r", claims=[note(q, 2, True)])
    assert row(q, notes)["prediction"] == 3
    q["options"][0]["body"] = "ㄴ, ㄴ"
    assert row(q)["status"] == "combination_review"


def test_impact_and_holds():
    b = predict([question()], [C, dict(C, question_id="q2", ready=False)])
    before = digest(b)
    hits = impact(b, ["93도1689", "233", "318"])
    assert hits[0]["cited"] == ["233", "93도1689"] and not hits[0]["candidates"]
    assert hits[1]["candidates"] == ["318"]
    assert digest(b) == before
    assert summarize(b["questions"], {})["accuracy"] is None
    score = summarize(b["questions"], {"q": 2})
    assert score["incorrect"] == 1 and score["errors"] == ["q"] and score["held"] == 1


@pytest.fixture
def bank(tmp_path):
    path = tmp_path / "bank.sqlite3"
    q = question()
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
        CREATE TABLE ranked_papers(id,subject,code,priority,year,source_release);
        INSERT INTO ranked_papers VALUES('p','형사소송법','08',1,2026,'r');
        CREATE TABLE questions(id,paper_id,ready,stem,passage,extra);
        CREATE TABLE options(question_id,position,body);
        CREATE TABLE units(question_id,id,kind,label,body);
        CREATE TABLE original_keys(question_id,answer,source,crosscheck,conflict);
        INSERT INTO original_keys VALUES('q','1','정답표','일치','0');
        """)
        db.execute("INSERT INTO questions VALUES('q','p',1,?,'','')", (q["stem"],))
        db.executemany("INSERT INTO options VALUES('q',:position,:body)", q["options"])
        db.executemany("INSERT INTO units VALUES('q',:id,:kind,:label,:body)", q["units"])
    return path


def test_grade_read_only(bank):
    batch = predict([question()], [C])
    before = bank.read_bytes()
    score = grade(batch, bank)
    assert score["overall"]["accuracy"] == 1 and score["years"]["2026"]["correct"] == 1
    assert bank.read_bytes() == before
    batch["questions"][0]["prediction"] = 2
    with pytest.raises(ValueError, match="decision"):
        grade(batch, bank)


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE original_keys SET conflict='1'",
        "UPDATE original_keys SET answer='1,2'",
        "UPDATE original_keys SET source='가안'",
        "DELETE FROM original_keys",
    ],
)
def test_ambiguous_keys_held(statement, bank):
    with closing(sqlite3.connect(bank)) as db, db:
        db.execute(statement)
    assert grade(predict([question()], [C]), bank)["overall"]["status"] == {"key_review": 1}


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE options SET body='변경'",
        "UPDATE ranked_papers SET source_release='v2'",
        "DELETE FROM questions",
        "UPDATE units SET id='missing'",
    ],
)
def test_refuse_mismatched_bank(statement, bank):
    with closing(sqlite3.connect(bank)) as db, db:
        db.execute(statement)
    with pytest.raises(ValueError):
        grade(predict([question()], [C]), bank)


def test_cli_snapshot_digest_and_no_overwrite(tmp_path, monkeypatch, capsys, bank):
    q, c, f = [tmp_path / n for n in ("questions", "concepts", "snapshot")]
    q.write_text(json.dumps(question()), encoding="utf-8")
    c.write_text(json.dumps(C), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["tool", "freeze", str(q), str(c), str(f)])
    main()
    token = capsys.readouterr().out.strip()
    with pytest.raises(SystemExit):
        main()
    monkeypatch.setattr(sys, "argv", ["tool", "score", str(f), str(bank), "--digest", token])
    main()
    assert json.loads(capsys.readouterr().out)["overall"]["correct"] == 1
    f.write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit):
        main()
    assert "digest mismatch" in capsys.readouterr().err


def test_pilot_has_references_but_no_answer_fields():
    notes = json.loads(
        (ROOT / "evaluation/datasets/exam_review_notes.json").read_text(encoding="utf-8")
    )
    assert len({c["unit_id"] for c in notes["claims"]}) == len(notes["claims"]) == 53
    for c in notes["claims"]:
        assert set(c) == {"unit_id", "source_digest", "truth", "references", "reason"}
        assert c["references"] and c["reason"].strip()


@pytest.mark.parametrize("end,truth", [("해당한다", False), ("해당하지 않는다", True)])
def test_warrant_claim_polarity(end, truth):
    text = "법관이 수사단계에서 구속영장을 발부한 경우 전심재판에 관여한 경우에 " + end
    assert arguments(text)[0]["truth"] is truth


def test_duplicate_reference_keeps_provenance():
    result = suggest(
        "압수수색영장을 제시하지 않아 위법수집증거가 된 피의자신문조서의 자백과 보강증거 및 증거동의",
        "",
        "pmix",
        None,
    )
    assert len(result["order"]) == len(set(result["order"]))
    for modules in result["reference_modules"].values():
        assert len(modules) == len(set(modules))
        assert set(modules) <= set(result["order"])


@pytest.mark.parametrize("tamper", ["proposition", "rule", "reason"])
def test_grade_replays_proposition_before_key_lookup(bank, tamper):
    batch = predict([question()], [C])
    u = batch["questions"][0]["units"][0]
    if tamper == "proposition":
        u["proposition"]["actors"] = ["피고인"]
    else:
        u["arguments"][0][tamper] = "다른 근거"
    with pytest.raises(ValueError, match="inconsistent proposition"):
        grade(batch, bank)


def test_indirect_check_never_changes_frozen_batch(bank):
    batch = predict([question()], [C])
    before = digest(batch)
    totals = grade(batch, bank)["option_key_consistency"]
    assert totals == dict(checked=1, agreed=1, skipped=0)
    with closing(sqlite3.connect(bank)) as db, db:
        db.execute("UPDATE original_keys SET answer='2'")
    assert grade(batch, bank)["option_key_consistency"]["agreed"] == 0
    with closing(sqlite3.connect(bank)) as db, db:
        db.execute("UPDATE original_keys SET conflict='1'")
    assert grade(batch, bank)["option_key_consistency"] == dict(checked=0, agreed=0, skipped=1)
    assert before == digest(batch)
