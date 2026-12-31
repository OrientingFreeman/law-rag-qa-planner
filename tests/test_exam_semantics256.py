from dataclasses import replace
from law_rag.reasoning.semantics256_frame import frame
from law_rag.reasoning.semantics256_normal import normalize
from law_rag.reasoning.semantics256_alignment import align, resolve
from types import SimpleNamespace
from law_rag.reasoning.semantics256_review import Reviewer, bind
from law_rag.reasoning.exam_live import digest
from tools.challenge_semantics256 import authored
from tools.probe_semantics256 import matrix, FILES, REVISION
from tools.pairs_semantics256 import variants
import pytest


def test_source_binding():
    text = "형사소송법 제1조에 따라 신청한 경우에는 법원은 3일 이내에 서류를 교부하여야 한다."
    f = frame(text)
    assert f.verify(text) and f.modality == "duty" and f.polarity is True
    for name in (
        "subject",
        "condition",
        "temporal",
        "authority",
        "effect",
        "action",
        "object",
        "modality",
    ):
        assert f.fields[name] and all(s.read(text) for s in f.fields[name])
    with pytest.raises(ValueError):
        replace(f, polarity=False).verify(text)
    with pytest.raises(ValueError):
        f.verify(text.replace("3일", "2일"))


def test_quote_is_not_conclusion():
    f = frame("법원은 ‘허가할 수 있다’는 말을 인용하였다.")
    assert f.polarity is None
    assert not f.fields["authority"]
    with pytest.raises(ValueError):
        frame("‘열람할 수 있다.")


@pytest.mark.parametrize(
    "a,b",
    [
        ("법원은 서류를 교부하여야 한다.", "서류가 법원에 의하여 교부되어야 한다."),
        ("기록을 검사는 제출할 수 있다.", "검사는 기록을 제출하는 것이 허용된다."),
        ("피고인은 증거를 제출하지 않으면 안 된다.", "被告人은 증거를 제출할 의무가 있다."),
        ("검사가 이뤄진 판결을 검토한다.", "검사가 이루어진 判決을 검토한다."),
    ],
)
def test_alignment(a, b):
    x, y = normalize(a), normalize(b)
    assert x.value == y.value and x.verify(a) and y.verify(b)
    for m in x.edits:
        assert m.source.read(a)
    with pytest.raises(ValueError):
        replace(y, value="다른말").verify(b)


def test_preserve_exceptions_and_quoted_content():
    s = "‘열람할 의무가 있다’는 특별한 사정이 없는 한 검사에게 적용되지 않는다."
    assert "열람할의무가있다" in normalize(s).value
    assert "없는한" in normalize(s).value
    assert normalize("의무가 없다").value != normalize("할 수 없다").value


@pytest.mark.parametrize(
    "other,result",
    [
        ("법원은 7일 이내에 서류를 교부할 의무가 있다.", "entailment"),
        ("법원은 7일 이내에 서류를 교부할 의무가 없다.", "contradiction"),
        ("법원은 7일 이내에 서류를 교부할 수 있다.", "neutral"),
        ("검사는 7일 이내에 서류를 교부해야 한다.", "neutral"),
        ("법원은 8일 이내에 서류를 교부해야 한다.", "neutral"),
        ("법원은 7일 이내에 기록을 교부해야 한다.", "neutral"),
        ("법원은 특별한 사정이 없는 한 7일 이내에 서류를 교부해야 한다.", "conditional"),
        ("법원은 7일 이내에 서류만을 교부하여야 한다.", "neutral"),
    ],
)
def test_same_scope(other, result):
    assert align("법원은 7일 이내에 서류를 교부하여야 한다.", other).relation == result


def test_conflicting_authorities():
    assert resolve(["contradiction", "entailment", "entailment"]) == "conflict"
    assert resolve([]) == "neutral"
    with pytest.raises(ValueError):
        resolve(["True"])


def book():
    raw = "법원은 신청이 있는 경우에는 기록을 교부하여야 한다."
    tl = SimpleNamespace(day="2020-01-01", docs={}, held=set(), edges=[])
    return SimpleNamespace(
        day=tl.day,
        tl=tl,
        history=[],
        titles={},
        current={"rows": {"cpa.1.0": {"text": raw}}},
        law=lambda k, p: dict(day=tl.day, id=k, hash=digest(raw)),
    )


def test_dated_decisions():
    b = book()
    reviewer = Reviewer(b)
    q = "법원은 신청이 있는 경우라면 기록을 교부할 의무가 없다."
    paths, result = reviewer.review(q)
    assert result == "contradiction" and paths[0]["query"] == digest([q, ""])
    assert reviewer.review(q.replace("법원", "검사")) == ([], "neutral")
    assert reviewer.review(q.replace("신청이 있는 경우라면", ""))[0] == []
    b.law = lambda *args: None
    assert reviewer.review(q) == ([], "conditional")


def test_future_and_wrong_trace():
    n = normalize("법원은 신청을 기각할 수 있다.")
    p = dict(trace=[dict(day="2022-01-01")], query=digest([n.value, ""]))
    with pytest.raises(ValueError):
        bind(n.value, n, p, "2021-01-01")
    with pytest.raises(ValueError):
        bind(n.value, n, dict(p, query="other"), "2023-01-01")


def test_nonparticle():
    assert "자신" in normalize("피고인 자신 이전에").value


def test_legacy_endings_do_not_swallow_conditions():
    assert (
        align("신청하면 열람할 수 있다.", "신청하면 열람할 수 없는 것은 아니다.").relation
        == "entailment"
    )
    assert (
        align("신청하면 열람할 수 있다.", "열람할 수 없는 것은 아니다.").relation == "conditional"
    )
    assert (
        align(
            "법원은 기록을 보존할 의무가 있다.", "법원은 기록을 보존할 의무를 지지 않는다."
        ).relation
        == "contradiction"
    )
    assert (
        align("기술적으로 분석할 수 있다.", "기술적으로 분석하는 것이 가능하다.").relation
        == "neutral"
    )


def test_separate_pairs():
    rows = list(authored())
    assert len({digest(r[3:5]) for r in rows}) == len(rows) == 36
    assert all(r[0] == "authored" and r[3] != r[4] for r in rows)
    probes = list(variants("법원은 7일 이내에 결정문을 교부하여야 한다."))
    assert {row[0] for row in probes} == {
        "condition",
        "actor",
        "time",
        "modal",
        "alternate",
        "reverse",
        "exception",
    }


def test_no_annotation_or_classifier_vote():
    row = next(authored())
    k = digest(row[3:5])

    def predict(r, label):
        return matrix({k: r}, dict(model=REVISION, files=FILES, labels={k: label}))[k]

    a = predict(row, "contradiction")
    b = predict(("other", "x", "time", row[3], row[4], "neutral"), "neutral")
    assert a["structured"] == b["structured"] == "entailment"
    with pytest.raises(ValueError):
        predict(row, None)
    with pytest.raises(ValueError):
        predict(row[:3] + ("tampered",) + row[4:], "neutral")


def test_compare_all_evidence_without_order():
    from tools.probe_semantics256 import grounding

    a, b = [dict(method="rule", trace=[dict(id=i)]) for i in ("a", "b")]
    assert grounding([a, b]) == grounding([dict(b, method="semantic_rule"), a])
    assert grounding([a, b]) != grounding([a])
    assert grounding([a, b]) != grounding([a, dict(b, method="other")])


def test_pair_accounting_and_unknowns():
    from tools.score_semantics256 import compare_pairs

    row = next(authored())
    k = digest(row[3:5])
    p = {k: dict(atom="neutral", klue="contradiction", structured="conditional")}
    counts = compare_pairs({k: row}, p)["authored"]["all"]
    assert counts["pairs"] == counts["klue_reversal"] == counts["conditional"] == 1
    assert counts["structured"] == 0
    with pytest.raises(ValueError):
        compare_pairs({k: row}, {})


def test_no_unsealed_scoring(tmp_path, monkeypatch):
    from tools import score_semantics256 as s

    lock = dict(role="development", version=256, code="stale", baseline=digest(s.read(s.base.LOCK)))
    monkeypatch.setattr(s, "LOCK", tmp_path / "registered")
    s.persist(s.LOCK, lock)
    s.persist(tmp_path / "lock256", lock)
    monkeypatch.setattr(s, "contrast", lambda *a: pytest.fail("opened held scores"))
    with pytest.raises(ValueError, match="unregistered"):
        s.score(tmp_path, tmp_path)


def test_registered_results():
    from tools.run_semantics256 import LOCK, DATA, code, base, read

    lock = read(LOCK)
    result = read(DATA / "exam_semantics256_scores.json")
    assert result["lock"] == digest(lock)
    assert lock["code"] == code() and lock["baseline"] == digest(read(base.LOCK))
    assert lock["role"] == "development" and set(lock["predictions"]) == {"2019", "2020"}
    before = read(DATA / "exam_reuse250_scores.json")
    assert result["overall"]["250"] == before["overall"]["250"]
    for year, detail in result["diagnostics"].items():
        row = result["years"][year]["256"]
        assert row["claims"] == sum(detail["direct"].values())
        assert row["answered"] == row["unresolved_per_question"]["0"]
        r = detail["regression"]
        assert r["pairs"] == before["diagnostics"][year]["perturbations"]["pairs"]
        assert r["pairs"] == sum(sum(c.values()) for c in r["by_kind"].values())
    assert result["contrast"]["evaluation"]["all"]["pairs"] >= 300
    for rows in result["contrast"].values():
        for key, total in rows["all"].items():
            assert total == sum(row[key] for name, row in rows.items() if name != "all")
        assert not rows["all"]["structured_unsafe"]
        assert not rows["all"]["structured_reversal"]
