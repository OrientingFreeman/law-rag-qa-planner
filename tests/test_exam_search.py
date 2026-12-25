"""Isolated retrieval, protected role changes, and candidate replay."""

import json
import sys
from itertools import product
import pytest
from law_rag.reasoning.exam_search import Index, index, local_index, align, PROJECTIONS, PREDICATES
from law_rag.reasoning.exam_knowledge import NORMS, catalog
from law_rag.reasoning.exam_propositions import analyze
from tools.evaluate_choices import main


@pytest.mark.parametrize(
    "query,target",
    [
        ("법원이 증거를 스스로 조사할 수 있는지", "relation.general.own_evidence"),
        ("재판 날짜를 직권으로 변경", "relation.general.hearing_date"),
        ("기소 이후 검사 진술조서의 증거능력", "analogy.post_statement"),
        ("항소심 불이익 변경 금지", "appeal.worse"),
        ("고소권자가 고소를 철회하는 방법", "analogy.withdraw"),
        ("경찰 피의자신문조서 내용 인정", "analogy.police_record"),
        ("피고인 사망 재판 형식", "ruling.death_or_dissolution"),
        ("재판이 늦어지면 기피할 수 있나요", "analogy.delay"),
        ("공판조서 열람을 거부당하면 증거능력은", "analogy.transcript"),
        ("체포현장 영장 청구 기한", "search.deadline"),
        ("빈곤 국선변호인 신청", "analogy.poverty"),
    ],
)
def test_search_is_not_judgment(query, target):
    candidates = index().search(query, limit=3)
    assert target in {c["topic"] for c in candidates}
    assert not any("truth" in c or "matched" in c for c in candidates)
    assert not analyze(query, 2025)[1]


# Independently specified paraphrases. No expected value is read from the index.
POWER = [
    ("재판장은", "직권에 의해", "재판 날짜를 변경", True),
    ("검사는", "공소장 사본이 송달된 후에도 제일심 선고 이전이면", "공소를 취하", True),
    ("변호인은", "검사가 증거서류의 열람과 등사를 거부하면", "법원에 열람·등사 허용을 신청", True),
    ("고소권자는", "수사기관 또는 법원에", "글이나 말로 고소를 철회", True),
    (
        "수사기관은",
        "보증금을 내고 석방된 피의자가 주거 제한을 어기면",
        "동일한 범죄로 재체포",
        True,
    ),
    (
        "수사기관은",
        "적부심으로 단순 석방된 피의자가 도망할 우려만으로",
        "같은 범죄로 재차 체포",
        False,
    ),
    ("피해자의 법정대리인은", "피해자 본인의 고소권이 소멸해도", "독립해서 고소", True),
    (
        "고등법원은",
        "재정신청인이 신청을 철회하면",
        "결정으로 신청인에게 절차 비용을 부담하게 ",
        True,
    ),
    ("법원은", "당사자가 신청하지 않아도", "증거를 조사", True),
    (
        "항소법원은",
        "피고인이 적법한 소환에도 정당한 사유 없이 한 차례만 불출석한 경우",
        "피고인의 진술 없이 판결",
        False,
    ),
]
DUTY = [
    ("법원은", "공판 개시 후 새 배심원이나 예비배심원이 참여하면", "공판절차를 갱신", True),
    (
        "합의부는",
        "제일심 공소장 변경으로 단독판사 관할이 되면",
        "사건을 단독판사에게 재배당",
        False,
    ),
    ("법원은", "특별한 사정이 없다면", "보석 청구를 받은 날로부터 일주일 이내에 결정", True),
    ("법원은", "피고인의 희망에 따라 배심재판을 진행하면", "별도의 개시결정을 ", False),
    (
        "법원은",
        "재정신청서를 송부받은 날로부터 10일 이내에",
        "피의자 외에 재정신청인에게도 그 사유를 통지",
        True,
    ),
]


def variants():
    for examples, endings in [
        (POWER, ("할 수 있다", "할 수 없는 것은 아니다", "할 수 없다", "하지 못한다")),
        (DUTY, ("하여야 한다", "할 의무가 있다", "할 필요가 없다", "하지 않아도 된다")),
    ]:
        for (a, b, c, value), (i, end), reverse in product(examples, enumerate(endings), range(2)):
            yield ((b + ", " + a) if reverse else (a + " " + b)) + " " + c + end + ".", (
                i < 2
            ) == value


@pytest.mark.parametrize("text,expected", list(variants()))
def test_paraphrases(text, expected):
    frame, hits = analyze(text, 2025)
    assert len(hits) == 1 and hits[0]["truth"] is expected
    assert all(c["references"] for c in frame["comparisons"])


@pytest.mark.parametrize(
    "text",
    [
        "검사는 직권에 의해 재판 날짜를 변경할 수 있다.",
        "재판장은 직권에 의해 재판 날짜를 변경해야 한다.",
        "법원은 특별한 사정이 있다면 보석 청구를 받은 날로부터 7일 이내에 결정해야 한다.",
        "검사는 공소장 사본이 송달된 후에도 제일심 선고 이후이면 공소를 취하할 수 있다.",
        "법원은 피고인의 희망에 반하여 배심재판을 진행하면 별도의 개시결정을 해야 한다.",
        "재판장은 직권으로 재판 날짜를 변경할 수 있다. 다만 그렇지 않은 경우도 있다.",
        "수사기관은 적부심으로 단순 석방된 피의자가 도망할 우려만으로 다른 범죄로 재차 체포할 수 있다.",
        "재정신청서를 받은 날부터 10일 이내에 피고인에게 통지해야 한다.",
        "체포현장 압수물을 계속 압수하려면 늦어도 체포시부터 48시간 이후에 압수수색영장을 청구해야 한다.",
        "검사는 재정신청서를 받은 날부터 10일 이내에 피의자에게 통지해야 한다.",
        "제3자는 서면 또는 구술로 고소를 철회할 수 있다.",
        "재판장은 직권으로 공판기일을 변경@허용",
    ],
)
def test_abstain(text):
    frame, hits = analyze(text, 2026)
    assert frame["hold"] and not hits


@pytest.mark.parametrize(
    "year,days,value", [(2018, 3, True), (2024, 3, False), (2026, 7, True), (None, 7, None)]
)
def test_temporal(year, days, value):
    frame, hits = analyze(
        f"준항고의 청구는 재판의 고지 있는 날부터 {days}일 이내에 하여야 한다.", year
    )
    if value is None:
        assert frame["hold"] == "date_review" and not hits
    else:
        assert hits[0]["truth"] is value


@pytest.mark.parametrize(
    "source,hours,truth", [("압수", 48, False), ("체포", 24, False), ("체포", 48, True)]
)
def test_clock(source, hours, truth):
    _, hits = analyze(
        f"체포현장 압수물을 계속 압수하려면 늦어도 {source}시부터 {hours}시간 이내에 압수수색영장을 청구해야 한다.",
        2024,
    )
    assert hits[0]["truth"] is truth


def test_chain():
    for end in ("공소기각결정을", "공소기각판결을", "면소판결을"):
        f, h = analyze(
            "동일사건이 사물관할을 달리하는 수개의 법원에 계속된 경우 합의부가 심판하고, 심판하지 않게 된 법원은 "
            + end
            + " 해야 한다.",
            2026,
        )
        assert h[0]["truth"] is (end == "공소기각결정을")
        assert h[0]["references"] == ["12", "328"]
        assert f["comparisons"][1]["depends_on"] == f["comparisons"][0]["topic"]
    _, h = analyze("기소 후 확정판결 없이 25년이 경과한 경우 면소판결을 해야 한다.", 2023)
    assert h[0]["truth"] and h[0]["references"] == ["249", "326"]


def test_registry_and_conflict(monkeypatch):
    assert all(not set(keys) - NORMS.keys() for keys in PROJECTIONS.values())
    assert all(
        "@" not in form or form.split("@")[-1] in {p[0] for p in PREDICATES} for form in PROJECTIONS
    )
    assert catalog("procedure-rule-132-2")["norms"][0]["authorities"]["procedure-rule-132-2"][
        "title"
    ].endswith("제132조의2")

    class Ambiguous:
        def rank(self, *args):
            return [("analogy.renew", 1), ("analogy.revoke", 0.9)]

    monkeypatch.setattr("law_rag.reasoning.exam_search.index", lambda: Ambiguous())
    monkeypatch.setitem(PROJECTIONS, "조건충돌", {"analogy.renew", "analogy.revoke"})
    assert align("조건 충돌", 2026) is None


def test_dense_adapter(tmp_path):
    class Encoder:
        def encode(self, texts, **opts):
            return [[1, 0] if "기피" in t else [0, 1] for t in texts]

    assert Index(Encoder()).search("기피")[0]["score"] > 0
    assert index().search("") == []
    with pytest.raises(ValueError):
        local_index(tmp_path / "no-model")
    with pytest.raises(ValueError):
        index().search("기피", limit=0)


def test_cli(monkeypatch, capsys):
    monkeypatch.setattr(
        sys, "argv", ["evaluate_choices", "search", "공판조서 열람 거부", "--limit", "2"]
    )
    main()
    data = json.loads(capsys.readouterr().out)
    assert len(data["candidates"]) == 2 and "truth" not in data
    assert data["review_required"]


def test_contrasts_do_not_expose_input():
    from law_rag.reasoning.exam_search import contrast

    diff = contrast(
        "익명사건의 검사는 재정신청서를 받은 날부터 7일 이내에 피의자에게 통지한다.",
        "petition.notify",
    )
    assert "검사" in diff["actors"]["query_only"]
    assert "법원" in diff["actors"]["candidate_only"]
    assert "7일이내" in diff["quantities"]["query_only"]
    assert "10일" in diff["quantities"]["candidate_only"]
    assert "익명사건" not in str(diff)


def test_retrieval_metrics():
    from law_rag.reasoning.exam_search import retrieval_audit

    metrics = retrieval_audit()
    assert metrics["total"] >= 150
    assert metrics["top_1"] <= metrics["top_3"] <= metrics["top_5"] <= metrics["top_12"]
    assert metrics["top_5"] >= 0.9 * metrics["total"]


def test_external_probe():
    from tools.evaluate_choices import probe

    row = [
        "다음 설명 중 옳은 것은?",
        "재판장은 직권으로 재판 날짜를 변경할 수 있다.",
        "근거 불명",
        "미분류",
        "미검토",
    ]
    result = probe([row], 2024)
    assert result["answered"] == 1 and result["units"] == 4 and result["proposed"] == 1
    assert "correct" not in result and "미분류" not in str(result)
    for bad in [[], [{"key": 2}], [[row[0] + "ㄱ. 가 ㄷ. 나", *row[1:]]], [row + [1]]]:
        with pytest.raises(ValueError):
            probe(bad, 2024)
