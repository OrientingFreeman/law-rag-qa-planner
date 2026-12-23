import json
import pytest

from law_rag.reasoning.hearsay import CHECKED, StatementUse, assess
from law_rag.reasoning.hearsay_choices import audit, suggest
from law_rag.reasoning.legal_schema import LegalReasoningSchema, ReviewStatus
from tools.review_hearsay import main


def check(**overrides):
    facts = dict(as_of=CHECKED, purpose="truth", form="oral", original="other")
    result = assess(StatementUse(**{**facts, **overrides}))
    assert result.to_dict()["admissibility"] is None
    graph = result.graph()
    assert all(n.review_status == ReviewStatus.REVIEW_REQUIRED for n in graph.nodes)
    assert LegalReasoningSchema.from_dict(json.loads(graph.to_json())).to_json() == graph.to_json()
    return result


@pytest.mark.parametrize("when", [None, "2026-10-01", "2023-01-01", "2026-12-24"])
def test_no_unverified_law_version(when):
    result = check(as_of=when, reliable=True, availability="unavailable")
    assert result.route == "date_review"
    assert not result.references


@pytest.mark.parametrize(
    "bad",
    [
        {"as_of": "2026-02-30"},
        {"reliable": "false"},
        {"consent": 1},
        {"original": "witness"},
        {"form": "prosecutor_record"},
        {"purpose": "proof"},
    ],
)
def test_reject_invalid_facts(bad):
    with pytest.raises(ValueError):
        StatementUse(**bad)


@pytest.mark.parametrize("use", ["utterance", "circumstance"])
def test_same_words_different_use(use):
    assert check(purpose=use).route == "needs_facts"
    assert check(purpose=use, reused_for_truth=False).route == "outside_rule"
    changed = check(purpose=use, reused_for_truth=True)
    assert changed.classification == "hearsay"
    assert "2020도17109" in changed.references
    assert check(purpose="unknown").classification == "unresolved"


def test_316_roles_and_denial():
    assert check(original="unknown").route == "needs_facts"
    assert check(original="accused", reliable=True).route == "candidate"
    assert check(reliable=True).route == "needs_facts"
    assert check(reliable=True, availability="unavailable").route == "candidate"
    result = check(reliable=True, availability="denied_in_court")
    assert "2008도6985" in result.references and result.route == "not_met"
    assert check(reliable=False, availability="unavailable").route == "not_met"


@pytest.mark.parametrize(
    "facts,expected",
    [
        ({"availability": "refused", "exceptional_refusal": False}, "not_met"),
        ({"availability": "refused", "exceptional_refusal": True}, "needs_facts"),
        ({"availability": "refused"}, "needs_facts"),
        ({"availability": "abroad_only"}, "needs_facts"),
        ({"availability": "unavailable"}, "candidate"),
        ({"availability": "available"}, "not_met"),
    ],
)
def test_314_requires_separate_findings(facts, expected):
    r = check(form="document_314", reliable=True, **facts)
    assert r.route == expected
    assert "314" in r.references and "316" not in r.references
    assert check(form="document_314", **facts).route != "candidate"


def test_312_content_is_not_accurate_recording():
    common = dict(form="police_record", lawful=True, accurate=True)
    assert check(**common, original="accused").route == "needs_facts"
    assert check(**common, original="accused", contents_accepted=False).route == "not_met"
    assert check(**common, original="accused", contents_accepted=True).route == "candidate"
    assert check(**common, record_reliable=True, cross_opportunity=False).route == "not_met"
    assert check(**common, record_reliable=True, cross_opportunity=True).route == "candidate"


def test_each_layer_has_independent_requirements():
    facts = dict(
        form="record_of_oral",
        lawful=True,
        accurate=True,
        cross_opportunity=True,
        record_reliable=True,
        availability="unavailable",
        reliable=True,
    )
    assert check(**facts).route == "candidate"
    for k in ("lawful", "accurate", "cross_opportunity", "record_reliable", "reliable"):
        assert check(**{**facts, k: False}).route == "not_met"
        assert len(check(**{**facts, k: None}).to_dict()["follow_up"]) == 1
    assert check(**{**facts, "availability": "available"}).route == "not_met"
    for form in ("repeated_oral", "record_of_repeated_oral"):
        assert check(**{**facts, "form": form}).route == "nested_review"


def test_review_boundaries():
    assert check(form="private_document").route == "form_review"
    assert check(consent=True).route == "consent_review"
    assert "318" not in check(consent=False).references
    assert check(as_of="2026-10-02", form="unknown").route == "form_review"


def sample():
    common = dict(question_id="q1", release="r1")
    q = dict(
        **common,
        schema="legal_choices.retrieval.v1",
        paper={"year": 2020, "subject": "형사소송법"},
        as_of=None,
        stem="제315조",
        passage="ㄱ. 새 문서\nㄴ. 다른 문서\n[[밑줄]] ㄱ",
        units=[{"id": "q1:option:1", "body": "○ ×"}, {"id": "q1:option:2", "body": "× ○"}],
    )
    c = dict(
        **common,
        schema="legal_choices.concept.v1",
        concept_id="hearsay",
        subject="형사소송법",
        primary=True,
        ready=True,
    )
    return q, c


def test_choice_symbol_matrix_and_no_data_leak():
    q, c = sample()
    report = audit([q], [c])
    assert report["derived"] == report["units"] == report["date_review"] == 2
    assert [r["unit_id"] for r in report["rows"]] == ["q1:derived:ㄱ", "q1:derived:ㄴ"]
    assert report["counts"] == {"documents": 2}
    q.update(original_key="SECRET", memo="SECRET")
    assert audit([q], [c]) == report
    assert "문서" not in str([x.get("body") for x in report["rows"]])


def test_malformed_or_partial_export_rejected():
    q, c = sample()
    for row in (
        dict(q, release="stale"),
        dict(q, passage="ㄱ. 하나"),
        dict(q, passage="ㄱ. 하나\nㄱ. 중복"),
        dict(q, units=[]),
        dict(q, schema="v2"),
    ):
        with pytest.raises(ValueError):
            audit([row], [c])
    with pytest.raises(ValueError):
        audit([q, q], [c])
    with pytest.raises(ValueError):
        audit([q], [dict(c, primary=False)])


def test_suggestions_are_not_facts():
    assert suggest("증언을 거부")["reference_candidates"] == ["314", "2009도6788", "2018도13945"]
    assert not suggest("미분류")["issues"]
    q, c = sample()
    q["units"] = [{"id": "q1:statement:ㄱ", "body": "재전문진술도 된다"}]
    q["stem"] = ""
    row = audit([q], [c])["rows"][0]
    assert row["unit_id"] == "q1:statement:ㄱ" and "nested" in row["issues"]
    assert row["review_required"] and "admissibility" not in row


def test_cli(tmp_path, monkeypatch, capsys):
    path = tmp_path / "input.json"
    path.write_text(json.dumps({"as_of": CHECKED, "purpose": "truth", "form": "oral"}))
    monkeypatch.setattr("sys.argv", ["review", "assess", str(path), "--graph"])
    main()
    data = json.loads(capsys.readouterr().out)
    assert data["metadata"]["route"] == "needs_facts"
    q, c = sample()
    path.write_text(json.dumps(q, ensure_ascii=False), encoding="utf-8")
    other = tmp_path / "concepts.jsonl"
    other.write_text(json.dumps(c))
    monkeypatch.setattr("sys.argv", ["review", "audit", str(path), str(other), "--summary"])
    main()
    data = json.loads(capsys.readouterr().out)
    assert "rows" not in data and data["units"] == 2


def test_manual_issue_review_and_version_check():
    from law_rag.reasoning.hearsay_choices import compare_pilot

    q, c = sample()
    report = audit([q], [c])
    expected = {"release": "r1", "primary_issue": {"q1:derived:ㄱ": "purpose", "q1:derived:ㄴ": None}}
    assert compare_pilot(report, expected) == dict(
        in_scope=1,
        primary_issue_found=0,
        missed=["q1:derived:ㄱ"],
        outside_scope=1,
        flagged_outside_scope=["q1:derived:ㄴ"],
    )
    with pytest.raises(ValueError):
        compare_pilot(report, dict(expected, release="invalid"))


def test_seizure_and_consent_are_not_automatically_hearsay():
    row = suggest("압수 절차에 문제가 있어도 증거로 쓰는 데 동의했다.")
    assert row["cautions"] and not row["issues"]
    mixed = suggest("위법수집 여부와 전문진술에 대한 동의를 함께 검토한다.")
    assert mixed["cautions"] and "oral" in mixed["issues"]
    assert suggest("제312조제1항")["cautions"]
