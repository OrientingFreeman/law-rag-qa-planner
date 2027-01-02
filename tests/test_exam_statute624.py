from hashlib import sha256
from types import SimpleNamespace
import pytest
from law_rag.reasoning.statute624 import decode, select, Statutes
from law_rag.reasoning.integrated274_core import Query

DAY = "2016-01-01"
RULE = "검사가 신청한 경우 법원은 서류를 확인할 수 있다."


def edition():
    data = (
        "---\n법령MST: 99999\n법령ID: '001671'\n시행일자: " + DAY + "\n---\n"
        "##### 제4조의2 (검사)\n\n**①** " + RULE + " <개정 2015.12.31>\n\n"
        "**②** 삭제 <개정 2015.12.31>\n\n"
        "##### 제5조 (목록)\n\n다음 경우에 해당한다.\n  1\\. 점검\n"
        "## 부칙\n##### 제1조 (시행일)\n공포한 날부터 시행한다."
    ).encode()
    spec = dict(
        family="cpa",
        version="99999",
        law="001671",
        day=DAY,
        sha256=sha256(data).hexdigest(),
    )
    return data, spec


def test_markdown_binding():
    data, spec = edition()
    rows = decode(data, spec)
    assert set(rows) == {"cpa.4-2.1", "cpa.5.0"}
    assert rows["cpa.5.0"][0]["items"]
    assert rows["cpa.4-2.1"][0]["text"] == RULE
    for raw, s in [(data + b"!", spec), (data, dict(spec, day="2017-01-01"))]:
        with pytest.raises(ValueError):
            decode(raw, s)


def test_edition_boundary_and_contradictions():
    rows = decode(*edition())
    db = SimpleNamespace(day=DAY, laws=rows)
    app = Statutes(db)
    q = Query(RULE, DAY)
    assert app.decide(q, None, None)[0]["state"] == "TRUE"
    assert (
        app.decide(Query(RULE.replace("있다", "없다"), DAY), None, None)[0]["state"]
        == "FALSE"
    )
    with pytest.raises(ValueError):
        app.decide(Query(RULE, "2015-12-01"), None, None)
    rows["cpa.4-2.1"][0]["text"] += "변경"
    with pytest.raises(ValueError):
        app.decide(q, None, None)


def test_no_future_law_or_delayed_provision():
    versions = [
        (dict(family=k, day=DAY), {k + ".1.0": "early"})
        for k in ("cpa", "rules", "jury")
    ]
    versions.append(
        (
            dict(family="cpa", day="2017-12-19"),
            {"cpa.477.6": "held", "cpa.3.0": "current"},
        )
    )
    assert select(versions, DAY)["cpa.1.0"] == "early"
    rows = select(versions, "2019-01-01")
    assert "cpa.477.6" not in rows and rows["cpa.3.0"] == "current"
    with pytest.raises(ValueError):
        select(versions, "2015-01-01")
