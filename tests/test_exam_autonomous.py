from types import SimpleNamespace

import pytest

from law_rag.reasoning.exam_auto import Engine, normal
from law_rag.reasoning.exam_auto_spans import eligible, spans
from law_rag.reasoning.exam_norms import NORMS
from law_rag.reasoning.exam_ranker import Ranker
from tools.auto_exam import solve, prepare
from tools.exam_independent import assessed
from tools.exam_holdout import parse_paper


def test_independent_boundaries():
    title = "형사소송법(7급)\n(과목코드 : 133)\n2025년 군무원 채용시험 응시번호 : 성명 :"
    pages = [f"형사소송법(7급) 6 - {i}\n" for i in range(1, 7)]
    pages[0] += title + "\n"
    for n in range(25):
        pages[n // 5] += f"{n+1}. 사례? 사실관계\n① 하나 ② 둘 ③ 셋 ④ 넷\n"
    s = "\f".join(pages)
    rows = parse_paper(s, 2025)
    assert len(rows) == 25 and len(assessed(rows[0])) == 4
    for broken in (s.replace("6 - 2", "6 - 3"), s.replace("②", "①"), s.replace("7급", "9급")):
        with pytest.raises(ValueError):
            parse_paper(broken, 2025)


def test_independent_projection():
    row = ["가장 적절하지 않은 것은?", "A", "B", "C", "D"]
    g = dict(prior=[True, False, None, True], blocked=[False] * 4, choice=None)
    r = solve(row, g)
    assert r["choice"] == 2 and r["truths"] == g["prior"]
    assert solve(["가장 적절하지 않은 것은? 사례", *row[1:]], g)["choice"] is None
    g["blocked"][2] = True
    assert solve(row, g)["choice"] is None
    with pytest.raises(ValueError):
        prepare(dict(year=2025, rows=[row], answers=[]), {}, {}, {})


def test_effect_and_cutoff():
    body = "검사는 의견을 서면으로 제출할 수 있다."
    docs = {
        "a": dict(
            day="2023-12-01",
            id="l123456",
            rows={"cpa.1.1": dict(text=body, title="의견", items=False)},
        )
    }
    idx = Engine(docs, "2024-01-01")
    assert idx.prove("", body)[0]["truth"]
    assert not idx.prove("", body.replace("있다", "없다"))[0]["truth"]
    assert not idx.prove("", body.replace("검사", "피고인"))
    assert not Engine(docs, "2023-11-30").prove("", body)


def run_rule(name, claim, context=""):
    norm = next(n for n in NORMS if n.name == name)
    docs = {
        k: SimpleNamespace(text=" ".join(t for i, t in norm.anchors if k == i))
        for k, _ in norm.anchors
    }
    assert not norm.match(context, normal(claim), {}, normal)
    r = norm.match(context, normal(claim), docs, normal)
    return r[0] if r else None


def test_limitation():
    s = "공소시효를 계산할 때는 초일을 산입한다."
    assert run_rule("limitations_day", s) is True
    assert run_rule("limitations_day", s.replace("한다", "하지 않는다")) is False
    assert run_rule("limitations_day", s.replace("공소시효", "상소기간")) is None
    assert (
        run_rule("prosecution_withdrawal", "검사는 제1심 판결 선고 전까지 공소를 취소할 수 있다.")
        is True
    )


def test_date_and_change_gates():
    first = min(r["day"] for r in spans().values())
    assert not list(eligible("1954-01-01", set()))
    docs = list(eligible(first, set()))
    assert docs and not list(eligible(first, {u.ref for u in docs}))


def test_court_boundaries():
    assert run_rule("pronouncement", "기피신청이 있어도 판결선고는 정지되지 않는다.") is True
    assert run_rule("pronouncement", "기피신청이 있어도 증인신문은 정지되지 않는다.") is None
    assert run_rule("order_review", "항고로 다툴 수 있다.") is None
    assert (
        run_rule(
            "indigence",
            "피고인이 빈곤으로 변호인을 선임할 수 없는 경우 직권으로 변호인을 선정해야 한다.",
        )
        is False
    )


def test_separate_evidence():
    assert (
        run_rule(
            "official",
            "외국공무원이 직무상 증명할 수 있는 사항에 관하여 작성한 문서",
            "당연히증거능력이있는서류",
        )
        is True
    )
    assert (
        run_rule("official", "외국공무원이 직무상 증명할 수 있는 사항에 관하여 작성한 문서") is None
    )
    assert (
        run_rule("juvenile", "소년보호사건에서 소년의 자백만으로 비행사실을 인정할 수 있다.")
        is True
    )
    assert run_rule("juvenile", "형사사건에서 소년의 자백만으로 비행사실을 인정할 수 있다.") is None


def test_hearing_and_time():
    assert (
        run_rule(
            "summary_request", "정식재판의 청구는 약식명령의 고지를 받은 날로부터 14일 이내에 한다."
        )
        is False
    )
    assert (
        run_rule(
            "bail_limit",
            "사형, 무기 또는 장기 10년이 넘는 징역에 해당하는 죄를 범한 때",
            "필요적보석제외",
        )
        is True
    )
    assert (
        run_rule(
            "bail_limit",
            "사형, 무기 또는 단기 10년이 넘는 징역에 해당하는 죄를 범한 때",
            "필요적보석제외",
        )
        is None
    )


def test_scope_changes():
    assert (
        run_rule(
            "representative",
            "피해자 본인의 고소권이 소멸하더라도 피해자의 법정대리인은 고소권을 행사할 수 있다.",
        )
        is True
    )
    assert run_rule("investigation", "친고죄에서 고소는 수사의 조건이다.") is False
    assert run_rule("investigation", "친고죄에서 고소는 소추의 조건이다.") is None


def test_category_elimination():
    row = [
        "당연히 증거능력이 있는 서류만을 모두 고른 것은? ㄱ. 가 ㄴ. 나 ㄷ. 다 ㄹ. 라",
        "ㄱ, ㄴ",
        "ㄴ, ㄷ",
        "ㄴ, ㄹ",
        "ㄱ, ㄹ",
    ]
    g = dict(prior=[False, True, True, None], blocked=[False] * 4, choice=None)
    assert solve(row, g)["choice"] == 2
    assert solve(row, g)["truths"][-1] is None


def test_custodian_and_warrant():
    s = "구치소에 구속된 자에 대한 송달은 구치소장에게 송달하면 구속된 자에게 전달된 여부와 관계없이 효력이 생긴다."
    assert run_rule("service", s) is True
    assert run_rule("service", s.replace("구치소장", "교도소장")) is None
    assert (
        run_rule(
            "unsigned_copy", "검사가 판사의 서명만 있고 날인이 없는 압수영장에 의하여 압수한 경우"
        )
        is None
    )


def test_cross_examination_distinguishes_leading_questions():
    from law_rag.reasoning.exam_auto_spans import cross

    assert not list(cross("2010-01-01"))
    assert {u.source for u in cross("2025-01-01")} == {"l228983"}
    idx = Engine({}, "2025-06-01")
    assert idx.prove("", "반대신문에서 새로운 사항에 대한 신문은 재판장의 허가가 필요하다.")[0][
        "truth"
    ]
    assert not idx.prove("", "반대신문에서 유도신문은 원칙적으로 허용된다.")
    assert not idx.prove(
        "", "반대신문에서 유도신문과 새로운 사항에 대한 신문은 모두 허가없이 허용된다."
    )[0]["truth"]


def test_ranker_permutation_and_separation():
    arms = ["불확실", "언제나 금지한다", "절대로 할 수 없다", "원칙적으로 허용된다"]
    model = Ranker([(arms, [False, False, False, True])])
    row = ["옳은 것은?", *arms]
    r = dict(truths=[None] * 4, choice=None, conflict=False)
    assert model.estimate(row, r)["candidate"] == 4
    assert model.estimate([row[0], *arms[::-1]], r)["candidate"] == 1
    assert model.estimate([row[0]] + ["동일"] * 4, r) is None
    assert model.estimate(row, dict(r, choice=3)) is None
    assert model.estimate(row, dict(r, conflict=True)) is None
    assert not any(r["truths"])


def test_similarity_influences_only_estimates():
    from law_rag.reasoning.exam_ranker import AuthoritySignals

    s = "재판장은 의견을 들은 이후에 신청을 기각할 수 있다."
    signals = AuthoritySignals(SimpleNamespace(sources={"u": SimpleNamespace(text=s)}))
    assert signals.score(s) > 0 and signals.score(s.replace("있다", "없다")) < 0
    assert signals.score("의견") == 0


def test_unparsed_count_is_not_four_claims():
    from tools.auto_exam import predict

    q = ["옳은 것의 개수는? 문장 목록", "1개", "2개", "3개", "4개"]
    b = {"year": 2025, "rows": [q]}
    r = predict(b, prepare(b, {}, {}, {}))["records"]
    assert len(r) == 1 and r[0]["choice"] is None and r[0]["truths"] == [None] * 4


def test_ranking_cannot_relabel_or_inflate_totals():
    from tools.score_autonomous import totals

    q = dict(choice=1, truths=[True, None, None, None], conflict=False)
    records = [q] * 19 + [dict(q, choice=None)]
    actual = totals(records, [None] * 19 + [dict(candidate=1)], [1] * 20)
    assert actual["passed"] and actual["correct"] == 19 and actual["decided"] == 20
    assert actual["additional_correct"] == 1 and actual["answered"] == 19
    assert not totals(records, [None] * 20, [2] + [1] * 19)["passed"]
    with pytest.raises(ValueError):
        totals([q], [dict(candidate=2)], [2])


def test_aggregate_diagnostics_and_locks(tmp_path):
    import json
    from tools.score_autonomous import evaluate, RESULT, totals

    for k in ("replay", "dev", "test"):
        (tmp_path / (k + ".json")).write_text("{}")
    with pytest.raises(ValueError, match="prediction drift"):
        evaluate(tmp_path, tmp_path, tmp_path / "no-key", tmp_path / "no-key")
    reports = json.loads(RESULT.read_text())
    for m in (reports["test"]["all"], reports["replay"]["all"], reports["development"]):
        assert sum(m["unit_coverage"].values()) == m["questions"]
        assert m["correct"] <= m["answered"] <= m["questions"] - m["estimates"]
        assert m["passed"] == (m["correct"] / m["questions"] >= 0.95)
    record = dict(truths=[True, None, None, False], choice=None, conflict=False)
    with pytest.raises(ValueError):
        totals([record], [dict(candidate=True)], [1])
