import pytest
from tools.exam_contribution import ARMS, freeze, paper


def test_freeze_all_arms():
    choices = dict.fromkeys(ARMS, 1)
    report = dict(records=[dict(arms=choices)])
    locked = freeze(report)
    assert set(locked["predictions"]) == set(ARMS)
    choices["rules"] = None
    assert locked["result"] != freeze(report)["result"]
    assert locked["predictions"]["direct"] == freeze(report)["predictions"]["direct"]
    with pytest.raises(ValueError):
        freeze(dict(records=[]))


def test_no_reserved_run(tmp_path):
    (tmp_path / "batches").mkdir()
    for y in (2017, 2018):
        (tmp_path / "batches" / str(y)).write_text('{"year":%d}' % y)
        with pytest.raises(ValueError):
            paper(tmp_path, y)


from law_rag.reasoning.exam_diagnostics import diagnose, implied_labels
from law_rag.reasoning.exam_composite import Split


def test_no_inferred_labels_from_counts_or_superlatives():
    for kind, stem in (("count", "개수"), ("single", "가장 적절한 것")):
        assert implied_labels([stem], Split(kind, ("A",), ("x",), (1, 2, 3, 4)), 1) == [None]


def test_error_signals_distinguish_proof_and_selection():
    r = dict(
        arms=dict(direct=2, rag=1, stage115=2, rules=None, integrated=1),
        kind="group",
        shared=True,
        checks=[
            dict(state="FALSE"),
            dict(state="UNKNOWN", differences=["actor", "force"], source=None),
        ],
    )
    assert set(diagnose(r, [True, False], 2)) == {
        "retrieval_regression",
        "selection_regression",
        "rule_disagrees_with_implied_label",
        "missing_assignment",
        "fact_scope_review",
        "legal_effect_review",
        "fact_application_review",
        "combination_review",
    }
    assert not diagnose(r, [False, True], 1)
