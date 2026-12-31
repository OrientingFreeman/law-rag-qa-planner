"""345–348. Isolated synthetic records and signed controls, no keys or network."""

from dataclasses import replace
import pytest
from tools import run_span348 as run, score_span348 as score, prepare_span348 as archive
from law_rag.reasoning.link334_index import Query, validate, digest
from law_rag.reasoning.span348_archive import Supplement
from law_rag.reasoning.span348_rank import citations
from law_rag.reasoning.span348_audit import diagnose, locate, clauses
from law_rag.reasoning.span348_controls import variants, check
from law_rag.reasoning.span348_index import readings
from law_rag.reasoning.integrated274_routes import plan
from law_rag.reasoning.meaning_norm import proof

DAY = "2020-01-01"
LAW = "각각 다른 법원은 사건을 이송할 수 있다."
PREFIX = (
    "형사소송법 제12조는 "
    + LAW[:-1]
    + '고 규정하고 있는데 여기서 말하는 "각각 다른 법원"이란 동등한 법원을 말하는 것이므로 사건이 각각 '
)
CLAIM = "형사소송법 제12조의 ‘각각 다른 법원’은 동등한 법원을 말한다."
ISSUE = "기피신청을 받은 법관이 소송진행을 정지하지 않고 한 소송행위의 효력(=무효) 및 그 후 기피신청에 대한 기각결정이 확정된 경우에도 동일한 법리가 적용되는지 여부(적극)"
REASON = "기피신청을 받은 법관이 형사소송법 제7조에 위반하여 본안의 소송절차를 정지하지 않은 채 그대로 소송을 진행하여서 한 소송행위는 그 효력이 없고, 이는 그 후 그 기피신청에 대한 기각결정이 확정되었다고 하더라도 마찬가지이다."


def document(**kw):
    return dict(
        dict(
            day="2015-01-01",
            ref="2015도123",
            body="【이 유】\n" + REASON,
            issue=ISSUE,
            articles="형사소송법 제7조",
            refs="",
            kind="판결",
            summary="",
        ),
        **kw,
    )


def application(**kw):
    return document(
        **dict(
            dict(
                ref="2015초12",
                body="【이 유】\n" + PREFIX + "계속된 이 사건은 이에 해당하지 않는다.",
                summary=PREFIX + "계속된 두 법원은 해당하지 않는다.",
                issue="관할",
                articles="형사소송법 제12조",
            ),
            **kw,
        )
    )


def fixture(docs=None, apps=None, reverse=False, law=LAW):
    rows = {
        "cpa.12.0": dict(text=law, title="관할"),
        "cpa.7.0": dict(text="기피신청이 있으면 소송진행을 정지한다.", title="기피"),
    }
    # More than twelve independent candidates so expansion has a budget.
    for i in range(20, 50):
        rows[f"cpa.{i}.0"] = dict(
            text="기피신청을 받은 법관이 소송행위를 한 때의 동등한 법원과 각각 다른 법원에 관한 조문 "
            + str(i),
            title="신청",
        )
    history = [dict(day="2010-01-01", id="v1", rows=rows)]
    book = run.core.Book(run.core.Timeline(docs or {}, DAY, [], {}), history)
    idx = run.Index(book)
    linked = run.Linked(idx, run.Aligned(idx), {})
    return run.Matcher(
        linked, linked, {}, idx.graph, reverse=reverse, applications=apps or {}
    )


def test_parse_citation_family_and_reset():
    raw = "[1] 형사소송법 제11조, 제12조의2 제3항 / [2] 형법 제17조, 제5조, 형사소송법 제9조 제1호"
    assert list(citations(raw)) == [("11", None), ("12-2", "3"), ("9", None)]


def test_bounded_candidates_and_order():
    q = Query(CLAIM, DAY)
    values = []
    for rev in [True, False]:
        idx = fixture({"p1": document()}, {"p2": application()}, rev)
        primary = idx.find(q)
        wide, mixed = idx.candidates[q]
        assert primary == idx.search.rank(q) == mixed[:12]
        assert len(mixed) == len(set(mixed)) == len(wide) == 24
        assert "p2" in mixed
        values.append((mixed, idx.supplement.manifest))
    assert values[0] == values[1]


@pytest.mark.parametrize(
    "changes",
    [
        {"body": ""},
        {"day": "2021-01-01"},
        {"articles": "형사소송법 제10조"},
        {"summary": PREFIX.replace("동등한", "상급") + "계속된 경우이다."},
        {
            "body": "【이 유】\n"
            + PREFIX
            + "계속된 이 사건이다. 다만, 이 경우는 예외이다."
        },
    ],
)
def test_invalid_definition(changes):
    idx = fixture(apps={"p2": application(**changes)})
    assert not list(idx.evidence(Query(CLAIM, DAY)))


def test_edition_and_ambiguity():
    idx = fixture(apps={"p2": application()}, law="같은 법원은 사건을 이송할 수 없다.")
    assert not list(idx.evidence(Query(CLAIM, DAY)))
    idx = fixture(apps={"p2": application(), "p3": application()})
    assert not idx.supplement.docs
    idx = fixture({"p1": document()})
    with pytest.raises(ValueError):
        Supplement(idx.book, {"p1": application()})


def test_spans():
    idx = fixture({"p1": document()})
    q = Query(REASON, DAY)
    found = locate(idx, q, "p1")
    assert found["role"] == "principle" and found["clauses"]
    assert not clauses("‘누락")
    assert locate(idx, q, "cpa.7.0")["role"] == "no_span"
    statute = Query("기피신청이 있으면 소송진행을 정지한다.", DAY)
    assert locate(idx, statute, "cpa.7.0")["role"] == "statute"
    assert locate(idx, q, "cpa.88.0")["role"] == "no_span"
    with pytest.raises(ValueError):
        diagnose(idx, q, dict(query="bad"), {}, (), (), ())


@pytest.mark.parametrize(
    "change",
    [
        {"issue": ISSUE.replace("적극", "소극")},
        {"articles": "형사소송법 제17조"},
        {"body": "【이 유】\n" + REASON + " 다만, 별도의 제한이 있다."},
        {"body": "【이 유】\n" + REASON.replace("없고", "있고")},
    ],
)
def test_reason_requires_corroboration(change):
    assert not list(readings(fixture({"p1": document(**change)}), "p1"))


def test_issue_only_not_a_proof():
    idx = fixture({"p1": document(body="【이 유】\n관련 사실은 기록에 따른다.")})
    assert idx.supplement.rank(Query(ISSUE, DAY)) == ["p1"]
    assert not list(readings(idx, "p1"))
    assert not list(idx.evidence(Query(ISSUE, DAY)))


@pytest.mark.parametrize("field", ["context", "goal", "hold", "topic"])
def test_isolation(field):
    idx = fixture(apps={"p2": application()})
    q = Query(CLAIM, DAY)
    assert list(idx.evidence(q))
    assert not list(idx.evidence(replace(q, **{field: "별도 조건"})))
    with pytest.raises(ValueError):
        idx.find(replace(q, day="2018-01-01"))


def test_signed_controls():
    idx = fixture({"p1": document()})
    ((reading, _),) = readings(idx, "p1")
    q = Query(reading.denied[0], DAY)
    ((p, r),) = idx.evidence(q)
    assert not p["truth"] and r == reading
    assert len(list(variants(q, r))) == 5
    assert all(x["ok"] for x in check(idx, q, p, r))
    del p["derivation"]["trace"]["invalid_act"]
    with pytest.raises(ValueError):
        validate(q, p)


def test_veto_and_conflict():
    idx = fixture(apps={"p2": application()})
    q = Query(CLAIM, DAY)
    app = run.SyntaxEngine(idx, run.MASK)
    primary = dict(paths={"primary": [], "application": []}, stop="", detail={})
    routes = plan(q)
    extra = dict(
        paths={k: [] for k in routes if k not in primary["paths"]},
        detail=dict(routes=routes, blocked=[]),
    )
    assert app.decide(q, primary, extra)[0]["state"] == "TRUE"
    extra["detail"]["blocked"] = ["authority"]
    assert app.decide(q, primary, extra)[0]["state"] == "UNKNOWN"
    extra["detail"]["blocked"] = []
    primary["paths"]["primary"] = [
        proof(
            q.text,
            "whole_paragraph",
            False,
            [dict(day=DAY, id="a", hash=digest("other"))],
        )
    ]
    assert app.decide(q, primary, extra)[0]["state"] == "CONFLICT"


def test_preparation():
    item = dict(
        법원명="대법원",
        사건번호="2019초기1",
        판례정보일련번호=10,
        선고일자=20190101,
        전문="이유",
        판결요지="",
        판시사항="",
        참조조문="",
        참조판례="",
        판결유형="결정",
    )
    assert set(
        archive.collect(
            [item, dict(item, 사건번호="2019도123"), dict(item, 선고일자=20201111)]
        )
    ) == {"p10"}
    with pytest.raises(ValueError):
        archive.collect([item, item])


def test_no_early_keys(tmp_path, monkeypatch):
    fake = tmp_path / "old"
    fake.write_text('{"version":344}')
    (tmp_path / "lock348").write_text("{}")
    monkeypatch.setattr(score, "LOCK", fake)
    monkeypatch.setattr(score, "key_marks", lambda *_: pytest.fail("opened key"))
    with pytest.raises(ValueError, match="unregistered"):
        score.score(tmp_path, tmp_path, tmp_path)


@pytest.mark.parametrize("field", ["rank", "linked", "wide"])
def test_incomparable_search(field):
    idx = fixture()
    q = Query(CLAIM, DAY)
    first = idx.find(q)
    wide, mixed = idx.candidates[q]
    linked = idx.baseline[q]
    row = dict(
        query=q.key,
        claim="synthetic",
        wide=digest(wide),
        linked=digest(linked),
        rank=digest(first),
        cohort="partial",
        licences=[],
    )
    c = dict(claim="synthetic", proofs=[dict(ids=[first[0]])])
    assert diagnose(idx, q, row, c, wide, linked, mixed)["group"] == "complete"
    row[field] = "changed"
    with pytest.raises(ValueError):
        diagnose(idx, q, row, c, wide, linked, mixed)


def test_revision_breaks_proof_even_after_reversion():
    idx = fixture(apps={"p2": application()})
    assert list(idx.evidence(Query(CLAIM, DAY)))
    stamp = idx.book.current
    idx.book.history.extend(
        [
            dict(day="2016-01-01", rows={}, id="earlier"),
            dict(stamp, day="2017-01-01", id="later"),
        ]
    )
    assert not list(idx.evidence(Query(CLAIM, DAY)))


def test_no_undated_or_unsupported_docket():
    idx = fixture({"p1": document()})
    assert not idx.supplement.rank(Query("기피", DAY))
    with pytest.raises(ValueError):
        idx.supplement.rank(Query(ISSUE, "2020-03-03"))
    idx.book.tl.held.add("2015도123")
    assert not list(readings(idx, "p1"))


def test_signed_statement_requires_each_condition():
    idx = fixture({"p1": document()})
    ((r, _),) = readings(idx, "p1")
    for raw in [
        r.affirmed[0].replace("정지해야함에도", ""),
        r.affirmed[0].replace("기각", "인용"),
        r.denied[1].replace("법관", "검사"),
    ]:
        assert not list(idx.evidence(Query(raw, DAY)))
