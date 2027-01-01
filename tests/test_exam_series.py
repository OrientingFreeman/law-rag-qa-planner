from dataclasses import replace
from types import SimpleNamespace
import pytest
from tools.series import (
    ARMS,
    DATA,
    read,
    code,
    prior,
    Reader,
    Query,
    releases,
    surface,
    overlay,
    path,
)
from law_rag.reasoning.series import Court, Law, digest

LAST = max(int(p.stem.split("_")[-1]) for p in DATA.glob("exam_series_[0-9]*.json"))


@pytest.mark.parametrize("n", range(492, LAST + 1, 6))
def test_registered(n):
    report = read(path(n))
    lock = report["seal"]
    assert lock["code"] == code(n) and lock["prior"] == prior(n)
    assert set(lock["years"]) == set(report["report"]) == {"2014", "2019", "2020"}
    for year, result in report["report"].items():
        assert set(result["scores"]) == set(ARMS)
        assert sum(result["distance"].values()) == 20
        for correct, answered, bound, right, compared, conflicts, delta in result[
            "scores"
        ].values():
            assert (
                0 <= correct <= answered <= 20
                and right <= compared <= bound
                and not conflicts
            )
            assert set(delta) <= {"UNKNOWN->TRUE", "UNKNOWN->FALSE"}


@pytest.mark.parametrize("m", releases(LAST))
def test_pairs(m):
    for prefix, a, b, old, new in m.PROBES:
        s = surface(prefix)
        pairs = [r for r in m.RULES if r.parse(s + surface(a))]
        assert len(pairs) == 1
        r = pairs[0]
        assert r.parse(s + surface(a))[1] != r.parse(s + surface(b))[1]
        assert not r.parse(s.replace(old, new) + surface(a))
        assert not r.parse("다만," + s + surface(a))
        assert r.effects and all(e.sources for e in r.effects)


def test_missing_scope_and_tamper():
    db = SimpleNamespace(day="2014-07-26", laws={}, case=lambda k: None)
    reader = Reader(db, LAST)
    prefix, a, *_ = releases(LAST)[0].PROBES[0]
    q = Query(prefix + a, db.day)
    assert reader.evaluate(q)[0] == "missing"
    for k in ("hold", "context", "goal", "topic"):
        assert reader.evaluate(replace(q, **{k: "different"}))[0] == "scope"
    with pytest.raises(ValueError):
        reader.evaluate(replace(q, day="2015-01-01"))
    unit = dict(id="sample", day=db.day, hash=digest("문구"))
    db.laws["sample"] = [dict(text="문구"), unit]
    law = Law("sample", ("문구",))
    assert law.bind(db)
    db.laws["sample"][0]["text"] += "추가"
    assert not law.bind(db)
    d = dict(day=db.day, ref="case", issue="요지", summary="", body="조건\n효과")
    db.case = lambda k: d
    c = Court("p", "case", digest(d), "요지", ("조건", "효과"))
    assert not c.bind(db)
    d["body"] = "조건과 효과"
    assert not c.bind(db)
    assert replace(c, pin=digest(d)).bind(db)
    with pytest.raises(ValueError):
        overlay(q, dict(query="different"), "scope", None)


def test_case_replay():
    from tools import series_context
    from pathlib import Path

    for n in range(546, LAST + 1, 6):
        assert read(path(n))["seal"]["adapter"] == digest(
            Path(series_context.__file__).read_text()
        )
