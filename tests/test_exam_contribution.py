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
