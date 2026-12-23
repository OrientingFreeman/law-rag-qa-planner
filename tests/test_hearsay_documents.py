import json
from pathlib import Path

import pytest

from law_rag.reasoning.hearsay import CHECKED, StatementUse, assess
from law_rag.reasoning.hearsay_choices import suggest
from law_rag.reasoning.hearsay_documents import Document
from law_rag.reasoning.legal_schema import LegalReasoningSchema
from tools.review_hearsay import main


def run(kind, *, facts=None, **kwargs):
    values = dict(
        form="document",
        purpose="truth",
        as_of=CHECKED,
        consent=False,
        document=Document(kind, **kwargs),
    )
    r = assess(StatementUse(**{**values, **(facts or {})}))
    graph = r.graph()
    assert LegalReasoningSchema.from_dict(json.loads(graph.to_json())).to_json() == graph.to_json()
    assert graph.metadata["admissibility"] is None
    assert graph.metadata["review_required"]
    return r


@pytest.mark.parametrize(
    "kind",
    ["trial", "inspection", "preservation", "prior_examination", "other_trial", "detention_review"],
)
def test_court_scope(kind):
    dated = {"same_case": kind == "trial"} if kind in ("trial", "other_trial") else {}
    assert run(kind, **dated).route == "needs_facts"
    r = run(kind, **dated, proper_procedure=True)
    assert r.route == "candidate"
    assert ("315" if kind in ("other_trial", "detention_review") else "311") in r.references
    assert run(kind, **dated, proper_procedure=False).route == "not_met"


def test_same_record_different_case():
    assert run("trial", same_case=False, proper_procedure=True).route == "not_met"
    assert run("other_trial", same_case=True, proper_procedure=True).route == "not_met"
    assert run("trial", proper_procedure=True).route == "needs_facts"
    assert "2003도5693" in run("detention_review").references


@pytest.mark.parametrize(
    "outside,route", [(True, "candidate"), (None, "needs_facts"), (False, "not_met")]
)
def test_substance_before_title(outside, route):
    r = run(
        "reported",
        outside_investigation=outside,
        formalities=True,
        author_response="confirmed",
        facts={"original": "accused", "reliable": True},
    )
    assert r.route == route
    assert "2024도11314" in r.references
    if not outside:
        assert "312" in r.references
        assert not any(c.key == "writer" for c in r.checks)


@pytest.mark.parametrize("kind", ["statement", "expert"])
def test_denial_and_opportunity(kind):
    args = dict(formalities=True, author_response="denied", objective_proof=True)
    if kind == "statement":
        args["outside_investigation"] = True
    for actor, opportunity, expected in [
        ("unknown", None, "needs_facts"),
        ("accused", None, "candidate"),
        ("other", True, "candidate"),
        ("other", None, "needs_facts"),
        ("other", False, "not_met"),
    ]:
        r = run(kind, **args, facts={"original": actor, "cross_opportunity": opportunity})
        assert r.route == expected and "제2항" in r.provision
    args["objective_proof"] = False
    assert run(kind, **args, facts={"original": "accused"}).route == "not_met"
    args.update(author_response="unavailable", objective_proof=True)
    r = run(kind, **args)
    assert "314" in r.references and r.route == "needs_facts"


def test_statement_form_cannot_be_skipped():
    r = run("statement", outside_investigation=True, author_response="confirmed", formalities=False)
    assert r.route == "not_met"
    assert (
        run("statement", outside_investigation=True, formalities=True, objective_proof=True).route
        == "needs_facts"
    )


def test_statement_recorded_by_another_person():
    args = dict(outside_investigation=True, formalities=True, author_response="confirmed")
    assert run("reported", **args, facts={"original": "other"}).route == "needs_facts"
    assert run("reported", **args, facts={"original": "accused", "reliable": False}).route == "not_met"
    assert (
        run("reported", **args, facts={"original": "other"}, speaker_authentication=True).route
        == "candidate"
    )
    r = run("tax_interview", **args, facts={"original": "other"}, speaker_authentication=True)
    assert "2022도8824" in r.references and r.route == "needs_facts"
    assert (
        run(
            "tax_interview",
            **args,
            facts={"original": "other", "reliable": True},
            speaker_authentication=True,
        ).route
        == "candidate"
    )


@pytest.mark.parametrize(
    "kind,fields,article",
    [
        ("certificate", ["certifiable_duty", "certification_purpose"], 1),
        ("business", ["business_need", "routine_recording", "independent_of_case"], 2),
        ("equivalent", ["comparable_trust", "no_cross_needed"], 3),
    ],
)
def test_315_does_not_assume_prerequisites(kind, fields, article):
    args = dict.fromkeys(fields, True)
    r = run(kind, **args)
    assert r.provision == f"제315조 제{article}호" and r.route == "candidate"
    for key in fields:
        assert run(kind, **{**args, key: False}).route == "not_met"
        assert run(kind, **{**args, key: None}).route == "needs_facts"


@pytest.mark.parametrize(
    "data",
    [
        None,
        [],
        {"kind": "business", "routine_recording": 1},
        {"kind": "statement", "author_response": "true"},
        {"kind": "reported", "objective_proof": True},
        {"kind": "unknown"},
        {"kind": "certificate", "same_case": False},
    ],
)
def test_reject_bad_document(data):
    with pytest.raises(ValueError):
        StatementUse(form="document", document=data)


@pytest.mark.parametrize(
    "facts,route",
    [
        ({"as_of": None}, "date_review"),
        ({"as_of": "2025-01-01"}, "date_review"),
        ({"consent": True}, "consent_review"),
        ({"purpose": "utterance", "reused_for_truth": False}, "outside_rule"),
    ],
)
def test_existing_guards_run_first(facts, route):
    r = run("inspection", proper_procedure=True, facts=facts)
    assert r.route == route and r.provision is None


def test_hint_is_not_judgment():
    assert suggest("수사보고서")["document_candidates"] == []
    assert "92도1211" in suggest("유인물 복사본을 첨부한 수사보고서")["reference_candidates"]
    r = suggest("형사조정위원이 진술을 기재한 서류")
    assert r["document_candidates"] == ["reported"]
    assert "2024도11314" in r["reference_candidates"]
    assert r["review_required"] and "route" not in r
    assert suggest("세무공무원이 작성한 진술서")["document_candidates"] == ["tax_interview"]


def test_example(monkeypatch, capsys):
    path = Path(__file__).resolve().parents[1] / "examples/legal_reasoning/hearsay_document.json"
    monkeypatch.setattr("sys.argv", ["review", "assess", str(path), "--graph"])
    main()
    data = json.loads(capsys.readouterr().out)["metadata"]
    assert data["route"] == "needs_facts" and len(data["follow_up"]) == 1
    assert data["provision"] == "제313조 제2항"


def test_title_alone_never_passes():
    from itertools import product

    from law_rag.reasoning.hearsay import PURPOSES
    from law_rag.reasoning.hearsay_documents import COURT, SPECIAL, WRITINGS

    dates = (None, "2026-10-01", CHECKED, "2026-12-24")
    flags = (None, True, False)
    for kind, when, purpose, reuse, consent in product(
        sorted(COURT | SPECIAL | WRITINGS), dates, sorted(PURPOSES), flags, flags
    ):
        use = StatementUse(
            form="document",
            document=Document(kind),
            as_of=when,
            purpose=purpose,
            reused_for_truth=reuse,
            consent=consent,
        )
        result = assess(use)
        assert result.route != "candidate", use
        assert (result.route == "date_review") == (when != CHECKED), use
        assert result.graph().metadata["admissibility"] is None
