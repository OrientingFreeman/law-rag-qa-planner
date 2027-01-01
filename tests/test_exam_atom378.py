from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS

import pytest

from law_rag.reasoning.atom378_syntax import classify, stats
from law_rag.reasoning.atom378_roles import resolve as bind, unique_recipient
from law_rag.reasoning.atom378_guards import clauses
from law_rag.reasoning.atom378_plan import plan
from law_rag.reasoning.atom378_sources import catalog, digest
from law_rag.reasoning.atom378_proof import resolve
from law_rag.reasoning.atom378_index import Matcher
from law_rag.reasoning.compound_sources import Book
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from tools import run_atom378 as run, score_atom378 as grade

DAY = "2020-01-02"
G1 = "검사가 기록을 접수한 경우에는 "
G2 = "특별한 사정이 없는 때에는 "
A = "법원은 서류를 보존하여야 한다."
B = "법원은 서류를 공개할 수 없다."
AB = "법원은 서류를 보존하여야 하며 이를 공개할 수 없다."
FORMS = "소송행위의 방식에서 고발과 고소, 상소의 취하, 변호인의 선임은 서면주의와 구두주의가 모두 적용된다."
GROUND = "관할에 관한 규정을 위반한 때"
APPEALS = GROUND + "에는 항소이유 또는 상고이유가 된다."
HEARING = "범죄로 인하여 사망한 피해자의 배우자가 피해자 진술을 신청하는 경우에는 법원은 법률이 정한 예외사유에 해당하지 않는 한 그를 증인으로 신문하여야 하며 피해의 정도 및 결과를 진술할 기회를 주어야 한다."
OVERRIDE = "공판준비기일에 당사자가 신청하지 못한 증거에 대하여는 소송이 현저히 지연되지 않는 경우에 한하여 법원이 공판기일에 직권으로 증거조사를 할 수 있다."


def book(*texts):
    rows = {
        f"cpa.10.{n}": dict(text=s, items=" 1. " in s) for n, s in enumerate(texts, 1)
    }
    return Book(
        NS(day=DAY, docs={}, edges=[]), [dict(day=DAY, id="synthetic", rows=rows)]
    )


def run_case(text, b):
    return resolve(Query(text, DAY), b, catalog(b))


def test_markers_and_quotation():
    assert classify("“또는”이라는 문구를 해석한다.")[0] == "other"
    assert classify("‘열린 문장")[0] == "unbalanced"
    kind, c = classify(G1 + G2 + AB)
    assert kind == "nested_or_restricted" and c["conditions"] == 2 and c["joins"] == 1
    assert classify("甲이 주장하는 경우에는")[0] == "scenario"
    with pytest.raises(ValueError):
        stats([dict(claim="same", target=False)] * 2)


@pytest.mark.parametrize("missing", ["이를", ""])
def test_subject_and_object(missing):
    guards, (a, b) = clauses(AB.replace("이를", missing))
    assert not guards
    assert a.actor == b.actor == "법원" and a.target == b.target == "서류"
    assert b.inherited == ("actor", "pronoun" if missing else "object")
    assert a.sign and not b.sign and a.mode != b.mode


@pytest.mark.parametrize(
    "text",
    [
        "이를 공개할 수 없다.",
        "법원은 이를 공개할 수 없다.",
        "법원은 서류를 열람할 수 있으며 검사는 이를 공개할 수 없다.",
        "다만, " + AB,
        "항상 " + AB,
        "“" + AB + "”",
        AB + " 다만, 예외가 있다.",
        "법원은 서류 또는 기록을 공개할 수 있다.",
        G1 + "법원은 서류를 보존하여야 하며 검사는 기록을 공개할 수 없다.",
        G1 + G1 + AB,
        "법원은 피고인을 소환할 수 있으며 이를 신문할 수 있다.",
        "법원은 서류를 보존하거나 공개할 수 있다.",
    ],
)
def test_no_unguarded_assignment(text):
    assert not plan(text)


def test_ambiguous_pronoun():
    assert not unique_recipient("그를", ("갑", "을"))
    assert not unique_recipient("그를", ())
    assert not bind("피고인은 이를 보관할 수 있다.")


def test_ordered_guards():
    b = book(G1 + G2 + A, G1 + G2 + B)
    state, request, rows, p = run_case(G1 + G2 + AB, b)
    assert state == "proved" and p["truth"] and len(rows) == 2
    assert len(p["derivation"]["trace"]) == 2 and len(set(p["ids"])) == 2
    assert run_case(G2 + G1 + AB, b)[-1] is None
    assert run_case(G1 + AB, b)[-1] is None
    assert run_case(G1.replace("경우에는", "경우에만") + G2 + AB, b)[-1] is None
    assert run_case(G1.replace("접수", "송달") + G2 + AB, b)[-1] is None


def test_topic_and_modifier():
    assert plan("법원은 " + G1 + "서류를 공개할 수 없다.") == plan(G1 + B)
    assert not run_case(A, book(A.replace("서류", "직권으로 서류")))[-1]


def test_no_inversion_of_only_if():
    prefix = G1.replace("경우에는", "경우에만")
    assert run_case(prefix + B, book(prefix + B))[0] == "proved"
    assert (
        run_case(prefix + B, book(prefix + B.replace("없다", "있다")))[0]
        == "incomplete"
    )


def test_missing_second_literal_after_false():
    other = A.replace("하여야 한다", "할 필요가 없다")
    state, _, rows, p = run_case(AB, book(other))
    assert state == "incomplete" and rows[0][1] is False and not p
    assert run_case(AB, book(other, B))[-1]["truth"] is False


def test_conflict_never_resolved_by_votes():
    assert run_case(AB, book(A, B, B, B.replace("없다", "있다")))[0] == "conflict"


def test_disjunction():
    def law(name):
        return (
            "다음 사유가 있을 경우에는 원심판결에 대한 "
            + name
            + "로 할 수 있다. 1. "
            + GROUND
        )

    b = book(law("항소이유"))
    state, _, rows, p = run_case(APPEALS, b)
    assert not p and state == "incomplete" and rows[0][1] is True
    p = run_case(APPEALS, book(law("항소이유"), law("상고이유")))[-1]
    assert p["truth"] and p["tree"]["result"]["op"] == "or"
    validate(Query(APPEALS, DAY), p)


def test_forms():
    b = book(
        "고소 또는 고발은 서면 또는 구술로써 검사 또는 사법경찰관에게 하여야 한다.",
        "변호인의 선임은 심급마다 변호인과 연명날인한 서면으로 제출하여야 한다.",
        "상소의 포기 또는 취하는 서면으로 하여야 한다. 단, 공판정에서는 구술로써 할 수 있다.",
    )
    state, _, rows, p = run_case(FORMS, b)
    assert state == "proved" and not p["truth"] and len(rows) == 8
    assert [r[1] for r in rows].count(False) == 1
    assert any(u.get("venue") == "공판정" for u in p["trace"])
    assert not run_case(FORMS.replace("고발과", "고소와"), b)[-1]
    assert not run_case(FORMS.replace("취하", "포기").replace("상소", "항소"), b)[-1]


def hearing():
    return book(
        "법원은 범죄로 인한 피해자 또는 그 법정대리인(피해자가 사망한 경우에는 배우자ㆍ직계친족ㆍ형제자매를 포함한다. 이하 이 조에서 “피해자등”이라 한다)의 신청이 있는 때에는 그 피해자등을 증인으로 신문하여야 한다. 다만, 다음 각 호의 어느 하나에 해당하는 경우에는 그러하지 아니하다. 1. 진술이 불필요한 경우",
        "법원은 제1항에 따라 피해자등을 신문하는 경우 피해의 정도 및 결과, 피고인의 처벌에 관한 의견, 그 밖에 당해 사건에 관한 의견을 진술할 기회를 주어야 한다.",
    )


def test_hearing():
    b = hearing()
    assert run_case(HEARING, b)[-1]["truth"]
    assert not run_case(
        HEARING.replace("진술할 기회를 주어야 한다", "진술하게 할 수 없다"), b
    )[-1]["truth"]
    for text in ("배우자", "법원", "법률이 정한 예외사유에 해당하지 않는 한", "사망한"):
        assert not run_case(HEARING.replace(text, ""), b)[-1]
    assert not run_case(HEARING.replace("배우자", "친구"), b)[-1]


def exception():
    return book(
        "공판준비기일에서 신청하지 못한 증거는 다음 각 호의 어느 하나에 해당하는 경우에 한하여 공판기일에 신청할 수 있다. 1. 그 신청으로 인하여 소송을 현저히 지연시키지 아니하는 때 2. 부득이한 사유가 있는 때",
        "제1항에도 불구하고 법원은 직권으로 증거를 조사할 수 있다.",
    )


@pytest.mark.parametrize(
    "change",
    [
        "reference",
        "direction",
        "actor",
        "exception",
        "number",
        "items",
        "caution",
        "transition",
    ],
)
def test_override(change):
    b = exception()
    assert [r[1] for r in run_case(OVERRIDE, b)[2]] == [True, True, False]
    first, second = b.current["rows"].values()
    if change == "reference":
        second["text"] = second["text"].replace("제1항", "제2항")
    if change == "direction":
        first["text"] = first["text"].replace("한하여", "따라")
    if change == "actor":
        second["text"] = second["text"].replace("법원", "검사")
    if change == "exception":
        second["text"] = second["text"].replace("에도 불구하고", "에 따라")
    if change == "number":
        first["text"] = first["text"].replace("2.", "3.")
    if change == "items":
        first["items"] = False
    if change in ("transition", "caution"):
        first[change] = True
    assert not run_case(OVERRIDE, b)[-1]


def test_tamper():
    b = exception()
    facts = catalog(b)
    b.current["rows"]["cpa.10.1"]["text"] += " 변형"
    with pytest.raises(ValueError):
        resolve(Query(OVERRIDE, DAY), b, facts)


def test_signed_integrity():
    p = deepcopy(run_case(AB, book(A, B))[-1])
    p["derivation"]["trace"].popitem()
    with pytest.raises(ValueError):
        validate(Query(AB, DAY), p)


def test_scope_and_controls():
    idx = object.__new__(Matcher)
    idx.book = book(A, B)
    idx.atomic_facts = catalog(idx.book)
    q = Query(AB, DAY)
    for key in ("hold", "goal", "context", "topic"):
        assert idx.atoms(replace(q, **{key: "x"}))[0] == "scope"
    with pytest.raises(ValueError):
        idx.atoms(replace(q, day="2019-01-01"))
    r = idx.inspect_atoms(
        q, dict(claim=digest(q.text), low=True, cause="unsupported_construction")
    )
    assert r["target"] and r["controls"].count("missing_leaf") == 2


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    target = tmp_path / "atom378"
    target.mkdir()
    run.persist(target / "lock378", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


TOPIC = "증거신청에 관한 결정"
CLAIM = TOPIC + "에 대해서는 다시 이의신청을 할 수는 없으나, 항고는 허용된다."
DENIAL = TOPIC + "에 대하여는 다시 이의신청을 할 수 없다."
ALLOW = TOPIC + "에 대하여는 항고를 할 수 있다."


def test_two_independent_remedies():
    assert run_case(CLAIM, book(DENIAL))[0] == "incomplete"
    assert run_case(CLAIM, book(DENIAL, ALLOW))[-1]["truth"]
    assert not run_case(CLAIM, book(DENIAL, ALLOW.replace("있다", "없다")))[-1]["truth"]
    for other in (
        ALLOW.replace("항고", "즉시항고"),
        ALLOW.replace("증거", "자료"),
        ALLOW.replace("항고", "다시 항고"),
    ):
        assert run_case(CLAIM, book(DENIAL, other))[0] == "incomplete"


@pytest.mark.parametrize("cause", ["current", "changed", "future", "transition"])
def test_cross_edition_remedy(cause):
    from law_rag.reasoning.cite310_laws import Edition

    b = book(DENIAL)
    item = dict(text=ALLOW, transition=cause == "transition")
    v = Edition(
        "rules", "2021-10-11" if cause == "future" else DAY, "test", {"8.0": item}
    )
    idx = NS(book=b, laws={"rules": [v]})
    facts = catalog(b, idx)
    q = Query(CLAIM, DAY)
    if cause == "changed":
        item["text"] = DENIAL
        with pytest.raises(ValueError):
            resolve(q, b, facts, idx)
    else:
        assert resolve(q, b, facts, idx)[0] == (
            "proved" if cause == "current" else "incomplete"
        )


def test_omitted_evidence_on_each_form():
    b = book(
        "고소 또는 고발은 서면 또는 구술로써 검사 또는 사법경찰관에게 하여야 한다.",
        "변호인의 선임은 심급마다 변호인과 연명날인한 서면으로 제출하여야 한다.",
        "상소의 포기 또는 취하는 서면으로 하여야 한다. 단, 공판정에서는 구술로써 할 수 있다.",
    )
    q = Query(FORMS, DAY)
    facts = catalog(b)
    for leaf in plan(FORMS).atoms:
        rest = facts.copy()
        rest.pop(leaf.key)
        assert resolve(q, b, rest)[0] == "incomplete"


def test_operator_arms(monkeypatch):
    monkeypatch.setattr(
        run.prior.Engine, "search", lambda *args: ([], dict(automatic="parse"))
    )
    app = object.__new__(run.Engine)
    b = hearing()
    app.registry = NS(atoms=lambda q: resolve(q, b, catalog(b)))
    q = Query(HEARING, DAY)
    app.arm = "full"
    assert app.search(q)[0]
    app.arm = "reduced"
    assert not app.search(q)[0]
    app.arm = "augmented"
    assert app.search(q)[0]
    monkeypatch.setattr(
        run.prior.Engine, "search", lambda *args: ([], dict(automatic="disputed"))
    )
    assert not app.search(q)[0]


def test_conflict_veto(monkeypatch):
    monkeypatch.setattr(
        run.prior.Engine, "decide", lambda *args: (dict(state="TRUE"), {})
    )
    app = object.__new__(run.Engine)
    b = book(A, B, B.replace("없다", "있다"))
    app.registry = NS(atoms=lambda q: resolve(q, b, catalog(b)))
    app.arm = "full"
    result, log = app.decide(Query(AB, DAY), {}, {})
    assert (
        result["state"] == "CONFLICT"
        and result["review"]
        and log["stop"] == "atomic_conflict"
    )


@pytest.mark.parametrize("shared", [False, True])
def test_no_shared_or_divergent_replay(tmp_path, shared):
    year = next(iter(run.DAYS))
    a, b = [
        tmp_path / "atom378" / mode / f"atom{year}" for mode in ("normal", "reverse")
    ]
    for p in (a, b):
        p.parent.mkdir(parents=True)
    a.write_text("{}")
    if shared:
        b.hardlink_to(a)
    else:
        b.write_text('{"changed":true}')
    with pytest.raises(ValueError, match="invalid replay"):
        run.freeze(tmp_path)


@pytest.mark.parametrize("left", [True, False, None])
@pytest.mark.parametrize("right", [True, False, None])
def test_conjunction_truth_table_with_abstentions(left, right):
    sources = []
    if left is not None:
        sources.append(A if left else A.replace("하여야 한다", "할 필요가 없다"))
    if right is not None:
        sources.append(B if right else B.replace("없다", "있다"))
    forward = run_case(AB, book(*sources))[-1]
    backward = run_case(AB, book(*reversed(sources)))[-1]
    for result in (forward, backward):
        if None in (left, right):
            assert result is None
        else:
            assert result["truth"] is (left and right)
            assert len(result["derivation"]["trace"]) == 2


@pytest.mark.parametrize(
    "connector", ["하여야 하며", "하여야 하고", "해야 하며", "해야 하고"]
)
def test_joint_authority(connector):
    source = "법원은 서류를 보존" + connector + " 공개할 수 없다."
    b = book(source)
    assert run_case(A, b)[-1]["truth"]
    assert run_case(B, b)[-1]["truth"]
    assert run_case(AB, b)[-1]["truth"]


def test_proof_binds_to_claim_and_query_date():
    p = run_case(AB, book(A, B))[-1]
    with pytest.raises(ValueError):
        validate(Query(AB.replace("법원", "검사"), DAY), p)
    with pytest.raises(ValueError):
        validate(Query(AB, "2020-01-01"), p)
