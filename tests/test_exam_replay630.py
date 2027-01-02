from dataclasses import replace
from types import SimpleNamespace
import json
import pytest

from law_rag.reasoning.auto600 import Integrated
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.replay630 import Rebuilt, Reader, digest
from tools.measure588 import DATA, SOURCES
from tools.measure606 import RANKS
from tools.measure630 import compare

DAY = "2019-03-01"
LINE = "검사가 신청한 경우 법원은 서류를 확인할 수 있다."


def db():
    laws = {}
    for family in ("cpa", "rules", "jury"):
        k = family + ".1.0"
        laws[k] = (
            dict(text=LINE, items=False, caution=False),
            dict(
                id=k,
                day="2017-07-01",
                source=family,
                document=digest(family),
                hash=digest(LINE),
            ),
        )
    return SimpleNamespace(day=DAY, laws=laws)


def test_rebuilt_checks_cutoff_and_source():
    d = db()
    engine = Rebuilt(d)
    q = Query(LINE, DAY)
    c, _ = engine.decide(q, None, None)
    assert c["state"] == "TRUE" and c["proofs"]
    with pytest.raises(ValueError):
        engine.decide(replace(q, day="2010-01-01"), None, None)
    d.laws["cpa.1.0"][0]["text"] += "*"
    with pytest.raises(ValueError):
        engine.decide(q, None, None)


def test_one_event_can_reach_integration_but_veto_wins():
    q = Query("법원은 서류를 확인할 수 있다.", DAY, context="검사 甲이 신청하였다.")
    d = dict(
        key="a", ref="a", heading="", summary="", body="【이 유】\n" + LINE, day=DAY
    )
    r = Reader([d])
    app = Integrated(Rebuilt(db()), r)
    assert app.decide(q, None, None)[0]["state"] == "TRUE"
    assert (
        app.decide(replace(q, context=q.context + " 이어서 철회하였다."), None, None)[
            0
        ]["state"]
        == "UNKNOWN"
    )
    assert app.decide(replace(q, hold="prior"), None, None)[0]["review"]


@pytest.mark.parametrize("stage", [606, 612, 618, 624, 630])
def test_reports(stage):
    data = json.loads((DATA / f"exam_auto{stage}.json").read_bytes())
    assert (
        data["stage"] == stage and data["source"] == SOURCES and data["ranks"] == RANKS
    )
    assert sum(data["stops"].values()) == sum(data["forms"].values()) == 243
    assert data["live"] == (stage == 630)
    for years in data["paths"].values():
        assert set(years) == {"2014", "2019", "2020"}
        for y, n in (("2014", 84), ("2019", 79), ("2020", 80)):
            row = years[y]
            assert row["claims"] == n == sum(row["stops"].values())
            assert (
                row["questions"] == 20 and 0 <= row["correct"] <= row["answered"] <= 20
            )
            assert row["answered"] <= row["unresolved_per_question"].get("0", 0)
            assert row["confirmed"] >= row["agreement"]["compared"]
    if stage == 630:
        compare(data)
        data["paths"]["combined624"]["2014"]["confirmed"] += 1
        with pytest.raises(ValueError):
            compare(data)
