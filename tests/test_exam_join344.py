"""339–344. Synthetic source inventories. No exam numbers, answer keys or network."""

from dataclasses import replace
import pytest
from tools import run_join344 as run, score_join344 as score
from law_rag.reasoning.join344_exposure import audit
from law_rag.reasoning.join344_search import expand
from law_rag.reasoning.join344_court import holdings
from law_rag.reasoning.join344_audit import gaps
from law_rag.reasoning.join344_law import statutory
from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.link334_index import Query, validate, digest
from law_rag.reasoning.integrated274_routes import plan
from law_rag.reasoning.meaning_norm import proof

DAY = "2020-10-10"
RULE = "법 제11조제1항의 규정에 의한 이의신청은 절차의 위반이 있거나 타당하지 아니함을 이유로 하여 이를 할 수 있다. 다만, 법 제12조의 규정에 의한 결정에 대한 이의신청은 절차의 위반이 있음을 이유로 하여서만 이를 할 수 있다."
ROWS = {
    "11.1": "검사 또는 피고인은 증거조사에 관하여 이의신청을 할 수 있다.",
    "12.0": "법원은 제7조 및 제7조의2의 증거신청에 대하여 결정을 하여야 하며 직권으로 증거조사를 할 수 있다.",
}
CLAIM = "검사 또는 피고인은 증거신청에 대한 법원의 결정에 대하여는 절차의 위반이 있거나 타당하지 아니한 경우에 이의신청을 할 수 있다."
TEXT = "신청인은 서면을 제출할 수 있다."
SUMMARY = (
    '형사소송법 제8조는 "'
    + TEXT
    + '"고 규정하고 있는바, 이 규정은 별도의 심사절차에는 그대로 적용될 수 없다.'
)
QUOTED = "형사소송법 제8조는 별도의 심사절차에도 그대로 적용된다."


def fixture(rows=ROWS, rule=RULE, docs=None, reverse=False):
    h = [
        dict(
            day="2010-01-01",
            id="law",
            rows={"cpa." + k: dict(text=v, title="결정") for k, v in rows.items()},
        )
    ]
    b = run.core.Book(run.core.Timeline(docs or {}, DAY, [], {}), h)
    idx = run.Index(b)
    lib = {
        "rules": [Edition("rules", "2014-01-01", "edition", {"13.0": dict(text=rule)})]
    }
    linked = run.Linked(idx, run.Aligned(idx), lib)
    return run.Matcher(linked, linked, lib, idx.graph, reverse)


def court(body=SUMMARY, statute=TEXT, cite="형사소송법 제8조"):
    docs = dict(
        p1=dict(
            day="2015-02-01",
            ref="2015도112",
            summary=SUMMARY,
            issue="",
            articles=cite,
            body="【이 유】\n" + body,
            refs="",
            kind="판결",
        )
    )
    return fixture({"8.0": statute}, docs=docs)


def inventory(name="a"):
    return dict(
        source=name,
        role="development",
        day=DAY,
        claims=[dict(text=TEXT, families=["가"], cases=["p1"], exposed=True)],
    )


def test_screening():
    a = inventory()
    b = inventory("b")
    b["role"] = "candidate"
    b["claims"][0].update(exposed=False, text=TEXT.replace(" ", ""))
    result = audit(a, b)
    assert result["counts"] == {"exact": 1, "family": 1, "case": 1}
    assert result["disposition"] == "review_required"
    assert audit(a, a)["disposition"] == "development"
    b["claims"][0].update(text="별개의 주장", families=[], cases=[])
    assert audit(a, b)["counts"] == {"incomplete": 1, "no_case_id": 1}


@pytest.mark.parametrize(
    "mutation", [{"answer": 1}, {"exposed": 1}, {"cases": "p1"}, {"text": ""}]
)
def test_inventory_requires_provenance(mutation):
    b = inventory()
    b["claims"][0].update(mutation)
    with pytest.raises(ValueError):
        audit(inventory(), b)


def test_balanced_budget():
    wide = tuple(range(24))
    primary = wide[:12]
    linked = expand(primary, wide, [[50, 51], [50, 52]], (90, 91))
    assert linked[:17] == primary + (90, 91, 50, 51, 52)
    assert len(set(linked)) == 24
    assert expand(primary, wide, [], range(30, 40)) == wide
    with pytest.raises(ValueError):
        expand(primary, wide[::-1], [])


def test_missing_both_types():
    wide = tuple("p" + str(i) for i in range(24))
    linked = wide[:12] + ("cpa.4.0",) + wide[13:]
    row = dict(claim="a", rank=digest(wide[:12]), audit=dict(state="partial"))
    check = dict(claim="a", proofs=[dict(ids=["p0", "p12", "cpa.4.0", "p99"])])
    catalog = set(wide + linked)
    result = gaps(row, check, wide[:12], wide, linked, catalog)
    assert result["kind"] == "court_law" and result["outside"] == 1
    assert result["wide"] == result["linked"] == 1 and result["missing"] == 3
    with pytest.raises(ValueError):
        gaps(row, check, wide[:12], wide, linked[:-1], catalog)


@pytest.mark.parametrize("reverse", [False, True])
def test_alternatives(reverse):
    idx = fixture(reverse=reverse)
    q = Query(CLAIM, DAY)
    assert idx.find(q) == idx.search.rank(q)
    (p,) = idx.joins(q)
    assert p["truth"] is False and len(p["ids"]) == 3
    assert len(p["derivation"]["trace"]) == 4
    only = replace(q, text=CLAIM.replace("있거나 타당하지 아니한", "있는"))
    assert idx.joins(only)[0]["truth"] is True
    del p["derivation"]["trace"]["standing"]
    with pytest.raises(ValueError):
        validate(q, p)


@pytest.mark.parametrize("field", ["context", "hold", "topic", "goal"])
def test_isolated(field):
    idx = fixture()
    assert not idx.joins(Query(CLAIM, DAY, **{field: "제한"}))
    with pytest.raises(ValueError):
        idx.joins(Query(CLAIM, "2001-01-01"))


@pytest.mark.parametrize("key", ["cpa.11.1", "cpa.12.0", "rules.13.0"])
def test_every_source(key):
    idx = fixture()
    assert not list(statutory(Query(CLAIM, DAY), idx, idx.search.catalog - {key}))


@pytest.mark.parametrize(
    "old,new",
    [
        ("검사", "법원"),
        ("이의신청", "항고"),
        ("할 수 있다", "하여야 한다"),
        ("절차의 위반", "다른 사유"),
    ],
)
def test_no_substitutions(old, new):
    assert not fixture().joins(Query(CLAIM.replace(old, new), DAY))


def test_temporal_veto():
    idx = fixture()
    old = idx.laws["rules"][0]
    idx.laws["rules"] = [replace(old, day="2022-02-02")]
    assert not idx.joins(Query(CLAIM, DAY))
    idx.laws["rules"] = [old, replace(old, source="other", rows={})]
    assert not idx.joins(Query(CLAIM, DAY))
    assert not fixture(rule=RULE.split("다만")[0]).joins(Query(CLAIM, DAY))


def test_quoted_rule():
    idx = court()
    q = Query(QUOTED, DAY)
    (p,) = holdings(q, idx, ["p1", "cpa.8.0"])
    assert p["truth"] is False
    validate(q, p)
    assert not list(holdings(q, idx, ["p1"]))
    idx.book.tl.held.add("2015도112")
    assert not list(holdings(q, idx, ["p1", "cpa.8.0"]))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"body": SUMMARY + " 다만, 예외가 있다."},
        {"body": SUMMARY.replace("없다", "있다")},
        {"statute": TEXT.replace("신청인", "피고인")},
        {"cite": "형사소송법 제9조"},
    ],
)
def test_disagreement(kwargs):
    assert not list(holdings(Query(QUOTED, DAY), court(**kwargs), ["p1", "cpa.8.0"]))


def test_engine():
    idx = fixture()
    q = Query(CLAIM, DAY)
    app = run.SyntaxEngine(idx, run.MASK)
    primary = dict(paths={"primary": [], "application": []}, stop="", detail={})
    routes = plan(q)
    extra = dict(
        paths={k: [] for k in routes if k not in primary["paths"]},
        detail=dict(routes=routes, blocked=[]),
    )
    assert app.decide(q, primary, extra)[0]["state"] == "FALSE"
    extra["detail"]["blocked"] = ["authority"]
    assert app.decide(q, primary, extra)[0]["state"] == "UNKNOWN"
    extra["detail"]["blocked"] = []
    primary["paths"]["primary"] = [
        proof(
            q.text,
            "whole_paragraph",
            True,
            [dict(day=DAY, id="a", hash=digest("other"))],
        )
    ]
    assert app.decide(q, primary, extra)[0]["state"] == "CONFLICT"


def test_no_early_key(tmp_path, monkeypatch):
    fake = tmp_path / "old"
    fake.write_text('{"version":338}')
    (tmp_path / "lock344").write_text("{}")
    monkeypatch.setattr(score, "LOCK", fake)
    monkeypatch.setattr(score, "key_marks", lambda *_: pytest.fail("opened key"))
    with pytest.raises(ValueError, match="unregistered"):
        score.score(tmp_path, tmp_path, tmp_path)


SCOPE = "공소사실 또는 적용법조의 추가, 철회 또는 변경"
EFFECT = "이 피고인의 불이익을 증가할 염려가 있다고 인정한 때에는 직권 또는 피고인이나 변호인의 청구에 의하여 피고인으로 하여금 필요한 방어의 준비를 하게 하기 위하여 결정으로 필요한 기간 공판절차를 정지할 수"
STAY = {
    "21.1": "검사는 법원의 허가를 얻어 공소장에 기재한 "
    + SCOPE
    + "을 할 수 있다. 이 경우에 법원은 공소사실의 동일성을 해하지 아니하는 한도에서 허가하여야 한다.",
    "21.2": "법원은 심리의 경과에 비추어 상당하다고 인정할 때에는 공소사실 또는 적용법조의 추가 또는 변경을 요구하여야 한다.",
    "21.3": "법원은 "
    + SCOPE
    + "이 있을 때에는 그 사유를 신속히 피고인 또는 변호인에게 고지하여야 한다.",
    "21.4": "법원은 전3항의 규정에 의한 " + SCOPE + EFFECT + " 있다.",
    "25.1": "구속기간은 1개월로 한다.",
    "25.2": "제1항에도 불구하고 특히 구속을 계속할 필요가 있는 경우에는 심급마다 1개월 단위로 1차에 한하여 결정으로 갱신할 수 있다. 다만, 상소심은 피고인 또는 변호인이 신청한 증거의 조사, 상소이유를 보충하는 서면의 제출 등으로 추가 심리가 필요한 부득이한 경우에는 2차에 한하여 갱신할 수 있다.",
    "25.3": "제8조, 제21조제4항, 제33조제1항 및 제2항의 규정에 의하여 공판절차가 정지된 기간 및 공소제기전의 체포ㆍ구인ㆍ구금 기간은 제1항 및 제2항의 기간에 산입하지 아니한다.",
}
TIME = "법원은 " + SCOPE + EFFECT + " 있고, 이 정지된 기간은 피고인의 구속기간에 산입"


def test_reverse_reference():
    idx = fixture(STAY)
    for ending, expected in [("한다", False), ("하지 않는다", True)]:
        q = Query(TIME + ending, DAY)
        (p,) = statutory(q, idx, idx.search.catalog)
        assert p["truth"] is expected and len(p["ids"]) == 7
        validate(q, p)
        for k in p["ids"]:
            assert not list(statutory(q, idx, idx.search.catalog - {k}))


@pytest.mark.parametrize(
    "key,old,new",
    [
        ("21.4", "법원은", "검사는"),
        ("25.3", "21조", "22조"),
        ("25.3", "아니한다", "않을 수 있다"),
        ("21.4", "전3항", "전2항"),
    ],
)
def test_no_invented_reference(key, old, new):
    idx = fixture({**STAY, key: STAY[key].replace(old, new)})
    assert not list(statutory(Query(TIME + "한다", DAY), idx, idx.search.catalog))


def test_previous_paragraphs():
    idx = fixture(
        {
            "15.1": "재심개시의 결정이 확정한 사건에 대하여는 제9조의 경우 외에는 법원은 그 심급에 따라 다시 심판을 하여야 한다.",
            "15.2": "다음 경우에는 제2조제1항, 제4조제1항제2호의 규정은 전항의 심판에 적용하지 아니한다. 1. 사망자 또는 회복할 수 없는 심신장애인을 위하여 재심의 청구가 있는 때 2. 유죄의 선고를 받은 자가 재심의 판결 전에 사망하거나 회복할 수 없는 심신장애인으로 된 때",
            "15.3": "전항의 경우에는 피고인이 출정하지 아니하여도 심판을 할 수 있다. 단, 변호인이 출정하지 아니하면 개정하지 못한다.",
            "15.4": "전2항의 경우에 재심을 청구한 자가 변호인을 선임하지 아니한 때에는 재판장은 직권으로 변호인을 선임하여야 한다.",
        }
    )
    q = Query(
        "회복할 수 없는 심신장애인을 위하여 재심을 청구한 자가 재심심판절차에서 변호인을 선임하지 아니한 때에는 재판장은 직권으로 변호인을 선임할 의무가 없다.",
        DAY,
    )
    (p,) = statutory(q, idx, idx.search.catalog)
    assert p["truth"] is False
    for key in p["ids"]:
        assert not list(statutory(q, idx, idx.search.catalog - {key}))
    assert not list(
        statutory(
            replace(q, text=q.text.replace("재판장", "법원")), idx, idx.search.catalog
        )
    )
