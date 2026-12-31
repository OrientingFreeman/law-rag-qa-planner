"""317-322. Synthetic controls for structure, context, source and resolution."""

from dataclasses import replace
import pytest
from law_rag.reasoning.syntax322_audit import classify, dependence
from law_rag.reasoning.syntax322_korean import read
from law_rag.reasoning.syntax322_scope import structure
from law_rag.reasoning.syntax322_context import complete
from law_rag.reasoning.syntax322_standard import analyze
from law_rag.reasoning.syntax322_index import StandardIndex, SyntaxEngine, Query
from law_rag.reasoning.integrated274_routes import plan
from law_rag.reasoning.meaning_norm import proof
from tools.run_syntax322 import core, Index, Aligned, Linked, digest, controls, MASK
from tools import score_syntax322

DAY = "2020-03-01"
A = "검사는 해당 서류를 제출할 수 있다."
B = "해당 서류의 제출은 검사에게 허용된다."
D = "검사는 해당 서류를 제출하여야 한다."
E = "등록이 취소된 때에는 보증인은 즉시 그 자격을 상실한다."
F = "등록이 취소되는 경우에도 보증인이 즉시 자격을 상실하는 것은 아니다."


def q(text, **attrs):
    return Query(text, DAY, **attrs)


def index(*texts, reverse=False, **extra):
    h = [
        dict(
            id="base",
            day="2014-01-01",
            rows={
                f"cpa.{i}.1": dict(text=raw, title="가상", **extra)
                for i, raw in enumerate(texts, 1)
            },
        )
    ]
    source = Index(core.Book(core.Timeline({}, DAY, [], {}), h))
    return StandardIndex(Linked(source, Aligned(source), {}), reverse)


def result(idx, text, **kw):
    paths, _ = idx.compare(q(text, **kw))
    return {p["truth"] for p in paths}


def packets(query):
    routes = plan(query)
    primary = dict(
        paths={"category": []} if query.topic else {"primary": [], "application": []},
        stop="",
        detail={},
    )
    extra = dict(
        paths={k: [] for k in routes if k not in primary["paths"]},
        detail=dict(routes=routes, blocked=[]),
    )
    return primary, extra


def test_baseline_flags():
    assert classify(q(A, context="공통 사실")) == ("scope", "context")
    assert classify(q("전혀 파악할 수 없는 표현")) == ("parse", "ending")
    c = dict(state="TRUE", claim="a", proofs=[dict(method="closed_mode")])
    assert dependence(c, dict(c, state="UNKNOWN")) == "specialized"
    with pytest.raises(ValueError):
        dependence(c, dict(c, claim="b"))


@pytest.mark.parametrize(
    "text",
    [
        A,
        B,
        "검사가 해당 서류를 제출할 수 있다.",
        "해당 서류는 검사에 의하여 제출될 수 있다.",
        "해당 서류가 검사에 의해 제출될 수 있다.",
    ],
)
def test_voice(text):
    assert analyze(q(text))[0].key == analyze(q(A))[0].key
    assert result(index(A), text) == {True}


@pytest.mark.parametrize(
    "text",
    [
        "해당 서류의 제출은 피고인에게 허용된다.",
        D,
        "검사만 해당 서류를 제출할 수 있다.",
        "해당 서류의 제출은 검사에게 권장된다.",
        "다만 검사는 해당 서류를 제출할 수 있다.",
        "검사는 신청이 있는 경우에만 해당 서류를 제출할 수 있다.",
    ],
)
def test_no_substitution(text):
    assert not result(index(A), text)


@pytest.mark.parametrize(
    "end,truth",
    [
        ("해야 한다", True),
        ("할 의무가 있다", True),
        ("하지 않으면 안 된다", True),
        ("할 의무가 없다", False),
        ("하지 않아도 된다", False),
        ("하여야 하는 것은 아니다", False),
    ],
)
def test_scoped_duty(end, truth):
    text = "검사는 해당 서류를 제출" + end
    assert result(index(D), text) == {truth}
    assert not result(index(A), text)


@pytest.mark.parametrize(
    "s",
    [
        "제출하지 않을 수 없다",
        "제출하지 아니할 수 없다",
        "제출하지 못할 수 없다",
        "제출할 수 없는 것은 아니다",
        "제출할 수 있지 않다",
    ],
)
def test_ambiguous_nested_negation(s):
    assert not result(index(A), "검사는 해당 서류를 " + s + ".")


@pytest.mark.parametrize(
    "guard,kind",
    [
        ("신청이 있는 경우에는", "if"),
        ("신청이 있는 경우에만", "only_if"),
        ("신청이 있는 경우에도", "concession"),
        ("특별한 사정이 없는 한", "exception"),
        ("신청이 없으면", "negative"),
        ("신청을 하더라도", "concession"),
    ],
)
def test_qualifiers(guard, kind):
    raw = guard + " " + A
    s = structure(raw)
    assert kind in {k for k, *_ in s.marks}
    if kind == "negative":
        assert "if" in {k for k, *_ in s.marks}
    assert not result(index(raw), A)
    assert not result(index(A), raw)


def test_internal_quote_and_missing_parenthesis():
    v = structure("검사는 ‘신청이 있는 경우에만’이라는 서류를 제출할 수 있다.")
    assert not v.marks and not v.safe
    assert not structure("검사는 (신청이 있는 경우 해당 서류를 제출할 수 있다.")
    assert not structure(A + " " + D)


def test_topic():
    text = "가상의 서류에 기재된 사실"
    topic = "별도 심사의 대상"
    query = q(text, topic=topic)
    built = complete(query)
    assert built.kind == "category" and built.query == query.key
    idx = index("가상의 서류에 기재된 사실은 별도 심사의 대상이 된다.")
    assert result(idx, text, topic=topic) == {True}
    assert not result(idx, text, topic="다른 심사의 대상")
    assert not complete(replace(query, context="혼합된 문맥"))
    assert not complete(replace(query, topic="알 수 없는 질문"))
    assert not complete(replace(query, text=A))
    check, _ = SyntaxEngine(idx, MASK).decide(query, *packets(query))
    assert check["state"] == "TRUE"


def test_single_antecedent_is_not_proof():
    context = "검사는 가상서류를 검토하였다."
    query = q("위 서류를 제출할 수 있다.", context=context)
    b = complete(query)
    assert b.text == "검사는가상서류를제출할수있다"
    assert analyze(query)[1] == "review"
    assert not index(b.text).compare(query)[0]
    assert not complete(replace(query, context=context + " " + context))
    assert not complete(replace(query, text="그 사건을 처리할 수 있다."))
    assert not complete(replace(query, hold="identity"))


@pytest.mark.parametrize(
    "text,answer",
    [
        (E, True),
        (F, False),
        (F.replace("상실하는 것은 아니다", "상실한다"), True),
        (E.replace("상실한다", "상실하지 않는다"), False),
    ],
)
def test_conditioned_transitions(text, answer):
    idx = index(E)
    assert result(idx, text) == {answer}
    assert result(idx, text.replace("등록", "자격")) == set()


@pytest.mark.parametrize(
    "text",
    [
        F.replace("등록", "인가"),
        F.replace("보증인", "대리인"),
        F.replace("즉시", "지체 없이"),
        F.replace("자격", "권한"),
        F.replace("상실", "회복"),
        F.replace("에도", "에만"),
        F.replace("취소되는", "취소하는"),
        F.split("경우에도 ")[1],
        "다만 " + F,
    ],
)
def test_event_non_equivalence(text):
    assert not result(index(E), text)


def test_real_contrast_in_another_domain():
    law = "신청이 접수된 경우에는 담당자는 지체 없이 접수증을 교부한다."
    # The bounded grammar only folds recognized punctual state changes.
    assert not result(index(law), law.replace("접수된", "완료된"))
    law = "계약이 성립한 경우에는 담당자는 지체 없이 계약서를 교부한다."
    assert result(
        index(law),
        "계약이 성립하는 때에는 담당자가 지체 없이 계약서를 교부하지 않는다.",
    ) == {False}


def test_cutoff_and_mutation():
    idx = index(A)
    with pytest.raises(ValueError):
        idx.compare(Query(A, "2020-03-02"))
    with pytest.raises(ValueError):
        idx.compare(q(""))
    idx.book.current["rows"]["cpa.1.1"]["text"] = B
    with pytest.raises(ValueError):
        idx.compare(q(A))
    assert not result(index(A, caution=True), A)
    assert not result(index(A, items=["추가 단서"]), A)
    assert not result(index(A + " 다만 제한한다."), A)


def test_conflict_and_veto():
    idx = index(A)
    query = q(B)
    primary, extra = packets(query)
    app = SyntaxEngine(idx, MASK)
    assert app.decide(query, primary, extra)[0]["state"] == "TRUE"
    extra["detail"]["blocked"] = ["authority"]
    assert app.decide(query, primary, extra)[0]["state"] == "UNKNOWN"
    extra["detail"]["blocked"] = []
    primary["paths"]["primary"] = [
        proof(
            B,
            "whole_paragraph",
            False,
            [dict(day=DAY, id="alt", hash=digest("different"))],
        )
    ]
    assert app.decide(query, primary, extra)[0]["state"] == "CONFLICT"
    assert result(index(A, A.replace("있다", "없다")), B) == {True, False}


def test_controls_and_order():
    a = index(A, D, E)
    b = index(A, D, E, reverse=True)
    assert a.manifest == b.manifest
    assert controls(a) == controls(b)
    assert controls(a)["counts"]["original"] == 3


def test_no_key_on_changed_replay(tmp_path, monkeypatch):
    f = tmp_path / "registered"
    f.write_text('{"version":322}')
    (tmp_path / "lock322").write_text("{}")
    monkeypatch.setattr(score_syntax322, "LOCK", f)
    monkeypatch.setattr(
        score_syntax322, "key_marks", lambda *_: pytest.fail("early key")
    )
    with pytest.raises(ValueError, match="unregistered"):
        score_syntax322.score(tmp_path, tmp_path, tmp_path)
