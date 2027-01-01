from dataclasses import replace
import pytest
from test_exam_effect438 import fixture, case, DAY
from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.scope450_index import Reader, read, prove, digest
from law_rag.reasoning import (
    scope450_service as service,
    scope450_appeal as appeal,
    scope450_history as history,
)
from tools import run_scope450 as run, score_scope450 as grade

APPEAL = "이의신청에 대한 결정에 의하여 판단이 된 사항에 대하여는 다시 이의신청을 할 수 없지만 항고는 허용된다."
REASON = "공정증서원본불실기재죄로 공소제기된 피고인이 해당 등기가 실체적 권리관계에 부합하는 유효한 등기라고 주장하는 경우 그 주장이 받아들여지지 않는 경우에는 유죄의 선고를 하는 것으로 부족하고 그에 대한 판단을 판결이유에 명시해야 한다."
SERVICE = "구치소에 구속된 사람에 대한 서류의 송달은 구치소장에게 송달하여 구속된 사람에게 전달되어야 효력이 생긴다."
ABSENCE = "형사소송법에 대리에 관한 명문의 규정이 없어도 소송행위의 대리는 허용된다."
GRANT = "고소 또는 그 취소는 대리인으로 하여금 하게 할 수 있다."


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    assert len(run.ARMS) == len(set(run.ARMS)) == 18
    out = tmp_path / "scope450"
    out.mkdir()
    run.persist(out / "lock450", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


def test_exception_inventory_and_separate_decisions(monkeypatch):
    idx = fixture(extra=appeal.REQUIRED).idx
    q = Query(APPEAL, DAY)
    reader = Reader(idx)
    assert reader.evaluate(q)[0] == "partial"
    monkeypatch.setattr(appeal, "REVIEWED", appeal.inventory(idx))
    state, f, rows, p = reader.evaluate(q)
    assert state == "proved" and [r[1] for r in rows] == [True, False]
    assert len(p["derivation"]["trace"]) == 2 and not p["truth"]
    assert {u["id"] for u in rows[1][2]} == set(appeal.REQUIRED)
    validate(q, p)
    assert not reader.evaluate(
        Query(APPEAL.replace("허용된다", "허용되지 않는다"), DAY)
    )[-1]
    assert not Reader(idx, True).evaluate(q)[-1]
    idx.laws["rules"][0].rows["141.0"] = dict(
        text="전항의 결정에 대하여 즉시항고할 수 있다."
    )
    assert reader.evaluate(q)[0] == "partial"
    with pytest.raises(ValueError):
        prove(idx, q, f, rows)


@pytest.mark.parametrize("k", list(appeal.REQUIRED) + ["rules.140.0"])
def test_each_condition_required(monkeypatch, k):
    idx = fixture(extra=appeal.REQUIRED, omit=k).idx
    monkeypatch.setattr(appeal, "REVIEWED", appeal.inventory(idx))
    assert not Reader(idx).evaluate(Query(APPEAL, DAY))[-1]


def anchor():
    title = "유죄판결에 명시될 이유"
    texts = [
        "형의 선고를 하는 때에는 판결이유에 범죄될 사실, 증거의 요지와 법령의 적용을 명시하여야 한다.",
        "법률상 범죄의 성립을 조각하는 이유 또는 형의 가중, 감면의 이유되는 사실의 진술이 있은 때에는 이에 대한 판단을 명시하여야 한다.",
    ]
    rows = {
        f"323.{n}": dict(title=title, text=t, caution=False, items=False)
        for n, t in enumerate(texts, 1)
    }
    return Edition("cpa", "1980-12-18", "l53850", rows)


def test_projection_only_exports_323_and_does_not_change_registry():
    idx = fixture().idx
    first = anchor()
    idx.laws["cpa"] = [first]
    first.rows["1.0"] = dict(text="다른 조문")
    view = history.projected(idx, "1971-01-01")
    assert len(view.laws["cpa"]) == 4
    assert all(set(v.rows) == {"323.1", "323.2"} for v in view.laws["cpa"][:-1])
    assert idx.laws["cpa"] == [first]
    assert history.projected(idx, "1963-12-16") is None
    assert history.projected(idx, first.day) is None


@pytest.mark.parametrize(
    "change", ["earlier", "tie", "partial", "new_source", "modified", "missing"]
)
def test_unexpected_edition_disables_projection(change):
    idx = fixture().idx
    v = anchor()
    versions = [v]
    if change == "earlier":
        versions.append(replace(v, day="1970-01-01"))
    if change == "tie":
        versions.append(replace(v, source="other"))
    if change == "partial":
        versions[0] = replace(v, partial=True)
    if change == "new_source":
        versions[0] = replace(v, source="other")
    if change == "modified":
        v.rows["323.1"]["text"] += " 변경"
    if change == "missing":
        v.rows.pop("323.2")
    idx.laws["cpa"] = versions
    assert not history.projected(idx, "1971-01-01")


def test_negative_and_positive_claims_do_not_collapse():
    f = read(REASON)
    assert [e.action for e in f.effects] == ["conviction_suffices", "express_finding"]
    assert [e.positive for e in f.effects] == [False, True]
    assert not read(REASON.replace("않는 경우", "않는 경우에만"))
    assert not read(REASON.replace("받아들여지지 않는", "받아들여지는"))
    assert not Reader(fixture().idx).evaluate(Query(REASON, DAY))[-1]


def service_cases():
    old = case(
        service.OLD + "그효력이생긴다",
        "재소자에 대한 송달방법",
        "형사소송법 제65조, 민사소송법 제169조",
    )
    old.update(
        day="1998-01-01",
        ref="1998도1",
        body="【이 유】\n"
        + service.OLD
        + "효력이생기는것이고(기존결정)소장이아닌교도한사람에게송달한것은적법한송달이라고할수는없겠으나별개의문제이다.",
    )
    tail = "재감자에대한재심기각결정의송달을교도소등의장에게하지아니하였으면무효이다"
    new = case(
        service.NEW + "다.따라서" + tail,
        "재감자에대한재심기각결정의송달을교도소등의장에게하지않은경우그송달의효력(무효)",
        "형사소송법제65조,민사소송법제182조",
    )
    new.update(
        day="2010-01-01",
        ref="2010모1",
        body="【이 유】\n"
        + service.NEW
        + "는바(형사소송법제65조,민사소송법제182조),"
        + tail
        + "(대법원1998.1.1.자98모1결정참조).",
    )
    return old, new


def delivery(*docs):
    idx = fixture(*docs, extra={"cpa.65.0": service.SCOPE + "."}).idx
    idx.laws["cpa"].append(replace(idx.laws["cpa"][0], day="1995-01-01"))
    return Reader(idx)


def test_service_needs_both_eras_and_distinct_signed_roles():
    old, new = service_cases()
    q = Query(SERVICE, DAY)
    for d in [old, new]:
        assert not delivery(d).evaluate(q)[-1]
    reader = delivery(old, new)
    state, f, rows, p = reader.evaluate(q)
    assert state == "proved" and [r[1] for r in rows] == [True, False]
    assert not p["truth"]
    validate(q, p)
    assert reader.evaluate(
        Query(SERVICE.replace("전달되어야", "전달되지 않아도"), DAY)
    )[-1]["truth"]
    with pytest.raises(ValueError):
        prove(reader.idx, q, f, rows[:1])
    assert not read(SERVICE.replace("구치소장", "교도소장"))
    assert not read(SERVICE.replace("구치소장", "직원"))


@pytest.mark.parametrize(
    "change", ["article", "body", "opinion", "future", "flag", "scope"]
)
def test_service_veto(change):
    old, new = service_cases()
    if change == "article":
        old["articles"] = new["articles"]
    if change == "body":
        new["body"] = new["body"].replace("장에게", "직원에게")
    if change == "opinion":
        old["issue"] = "다른 사건"
    reader = delivery(old, new)
    if change == "future":
        reader.idx.laws["cpa"][1] = replace(reader.idx.laws["cpa"][1], day="2023-01-01")
    if change == "flag":
        reader.idx.laws["cpa"][0].rows["65.0"]["caution"] = True
    q = Query(SERVICE, DAY)
    if change == "scope":
        q = replace(q, context="구속 전")
    assert not reader.evaluate(q)[-1]


@pytest.mark.parametrize("term", ["고소", "고소취소"])
def test_express_authorization_does_not_extend_to_other_acts(term):
    idx = fixture(extra={"cpa.236.0": GRANT}).idx
    for generic in (True, False):
        reader = Reader(idx, generic)
        assert reader.evaluate(Query(term + "의 대리는 허용된다.", DAY))[-1]["truth"]
        assert not reader.evaluate(Query(term + "의 대리는 허용되지 않는다.", DAY))[-1][
            "truth"
        ]
        assert not reader.evaluate(Query("고발의 대리는 허용된다.", DAY))[-1]
        assert not reader.evaluate(Query(ABSENCE, DAY))[-1]
    assert not read("예외적으로 " + ABSENCE)
    assert not read("고소의 대리는 허용되어야 한다.")


def test_conflicting_delegations_abstain():
    idx = fixture(
        extra={"cpa.236.0": GRANT, "cpa.2.0": "고소는 대리인에 의하여 할 수 없다."}
    ).idx
    assert Reader(idx).evaluate(Query("고소의 대리는 허용된다.", DAY))[0] == "conflict"


def test_audit_detects_changed_leaf_ids_and_review_status():
    from tools.gaps_scope450 import signed_leaves

    q = Query(SERVICE, DAY)
    _, f, rows, p = delivery(*service_cases()).evaluate(q)
    c = dict(proofs=[p], state="FALSE", stop="proved", review=False)
    assert signed_leaves(q, f, c) == {
        "institution_head.true": 1,
        "onward_required.false": 1,
    }
    for bad in (
        dict(c, proofs=[]),
        dict(c, review=True),
        dict(c, state="TRUE"),
        dict(c, stop="review"),
    ):
        with pytest.raises(ValueError):
            signed_leaves(q, f, bad)
    with pytest.raises(ValueError):
        signed_leaves(q, replace(f, effects=f.effects[:1]), c)
    p["derivation"]["trace"].popitem()
    with pytest.raises(ValueError):
        signed_leaves(q, f, c)


@pytest.mark.parametrize(
    "text", [APPEAL, SERVICE, REASON, ABSENCE, "고소의 대리는 허용된다."]
)
def test_never_transfer_unrelated_context(text):
    r = delivery(*service_cases())
    q = Query(text, DAY)
    assert read(text)
    for field in ("context", "goal", "topic", "hold"):
        assert r.evaluate(replace(q, **{field: "별건"}))[0] == "scope"
    for prefix in ("다만,", "항상", "예외적으로", "원심은"):
        assert not read(prefix + text)
    with pytest.raises(ValueError):
        r.evaluate(replace(q, day="2003-08-15"))


def test_generic_delegation_supports_alternate_forms_and_missing_guards():
    reader = Reader(fixture(extra={"cpa.236.0": GRANT}).idx, True)
    for s in (
        "고소는 대리인에 의하여 할 수 있다.",
        "고소는 대리인으로 하여금 하게 할 수 있다.",
        "고소는 대리인을 통하여 할 수 있다.",
    ):
        assert reader.evaluate(Query(s, DAY))[-1]["truth"]
    assert not reader.evaluate(Query("고소는 변호인만 할 수 있다.", DAY))[-1]
    assert not reader.evaluate(
        Query("고소는 대리인에 의하여 할 수 있다. 다만, 허가를 받아야 한다.", DAY)
    )[-1]
    scoped = Reader(
        fixture(extra={"cpa.236.0": "검사의 허가를 받은 경우 " + GRANT}).idx, True
    )
    assert not scoped.evaluate(Query("고소의 대리는 허용된다.", DAY))[-1]


def registration():
    from law_rag.reasoning.scope450_reasons import ISSUE

    note = "공정증서원본불실기재죄및그행사죄로공소가제기된경우피고인이당해등기가실체적권리관계에부합하는유효한등기라고주장하는것은공소사실에대한적극부인에해당할뿐,범죄의성립을조각하는사유에관한주장이라고는볼수없으므로그주장이받아들여지지아니한다면그대로유죄의선고를함으로써족하고반드시그에대한판단을판결이유에명시하여야만하는것은아니다"
    d = case(note, ISSUE + "(소극)", "형사소송법 제323조, 형법 제228조")
    d["body"] = (
        "【이 유】\n설령그와같은주장이있었다하더라도"
        + note.removesuffix("아니다")
        + "아니라할것이므로명시적인판단을하지아니한채유죄의선고를하였다고하더라도이를들어판단유탈의위법이있다고볼수없다}"
    )
    return d


def sentencing(d):
    idx = fixture(d, extra={"cpa.323.1": "판결 이유를 명시한다."}).idx
    idx.laws["criminal"] = [
        Edition(
            "criminal",
            "2001-01-01",
            "test",
            {"228.1": dict(text="기재행위에 대한 규정이다.")},
        )
    ]
    return Reader(idx)


def test_counterexample_only_refutes_unqualified_duty():
    reader = sentencing(registration())
    q = Query(REASON, DAY)
    state, _, rows, p = reader.evaluate(q)
    assert state == "proved" and [r[1] for r in rows] == [False, False]
    validate(q, p)
    for s in (
        REASON.replace("부족", "충분"),
        REASON.replace("명시해야 한다", "명시할 필요가 없다"),
    ):
        assert reader.evaluate(Query(s, DAY))[0] == "partial"


@pytest.mark.parametrize("field", ["issue", "summary", "body", "articles"])
def test_counterexample_needs_all_four_sections(field):
    d = registration()
    d[field] = (
        d[field]
        .replace("소극", "적극")
        .replace("적극부인", "단순부인")
        .replace("제228조", "제229조")
    )
    assert not sentencing(d).evaluate(Query(REASON, DAY))[-1]


def test_referral_does_not_extend_to_an_unsupported_period():
    for day in ("2014-06-30", "2021-01-01"):
        idx = delivery(*service_cases()).idx
        idx.book.day = day
        assert service.referral(idx, "1998-01-01") is None
