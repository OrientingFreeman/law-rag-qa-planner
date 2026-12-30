from dataclasses import replace
import pytest
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_claim_audit import annotations, ticket, inventory, obstacle

U = Unit("p1.1", "18도1", "제목", "법원은 신청을 받아야 한다.", "p1", "2018-02-01", "discovery")


def test_blind_review_binds_text_and_source():
    a = ticket("a", U.day, "신청을 수리한다.", "", [U])
    assert not annotations([a], [a])
    with pytest.raises(ValueError):
        ticket("a", "2017-12-31", "claim", "", [U])
    b = dict(
        a,
        value=False,
        reason="해당 문구와 반대",
        citations=[dict(id=U.key, start=0, end=3, quote="법원은")],
    )
    assert annotations([a], [b]) == {a["id"]: False}
    for change in (
        dict(value=1),
        dict(input={}),
        dict(citations=[]),
        dict(citations=[dict(id=U.key, start=-1, end=3, quote="법원은")]),
    ):
        with pytest.raises(ValueError):
            annotations([a], [dict(b, **change)])
    with pytest.raises(ValueError):
        annotations([a, a], [b, b])


def test_audit_distinguishes_condition_and_missing_sources():
    c = dict(state="CONDITIONAL", claim="x")
    assert obstacle(c, dict(signals=["review_only", "unresolved_condition"])) == "review_only"
    assert obstacle(dict(c, blocked=["change"]), dict(signals=[])) == "authority_review"
    row = dict(checks=[c], audit=[dict(id="y", before="interpretation", claim="x")])
    assert inventory([row])["missing"] == {"1": 1}
    with pytest.raises(ValueError):
        inventory([row, row])
