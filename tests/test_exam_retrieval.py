import json
from types import SimpleNamespace
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_live_grounding import Grounding
from tools.audit_retrieval import audit


def source(key, text, day="2019-01-01"):
    return Unit(key, key, "", text, "p12345", day, "precedent_review")


def engine(*units):
    return SimpleNamespace(day="2020-09-26", sources={u.key: u for u in units})


def test_diagnose_preserves_plan_and_hides_text():
    s = "긴 문장을 대조하기 위한 합성 시험 문구를 여기에 기록한다"
    g = Grounding(engine(source("a", s), source("b", "가나다라마바사아자차" * 40)))
    row = ["질문?", s, "짧다", "가나다라마바사아자차" * 3, "일치하지않는주제" * 5]
    report = audit(dict(rows=[row], year=2020, overlaps=[]), g)
    assert report["miss_reasons"] == {"short": 1, "long_unit": 1, "no_overlap": 1}
    assert report["records"][0]["hits"] == g.search(row)
    assert s not in json.dumps(report, ensure_ascii=False)


def test_expansion_is_disjoint_and_requires_complete_verified_cache(tmp_path):
    import pytest
    from law_rag.reasoning.exam_precedent_sources import case_specs, load_cases, SCHEMA

    assert len(case_specs(expansion=True)) == 103
    with pytest.raises(ValueError):
        case_specs(expansion=True, supplement=True)
    f = tmp_path / "extra"
    f.write_text(json.dumps(dict(schema=SCHEMA, cases=[])))
    with pytest.raises(ValueError, match="incomplete"):
        load_cases(f, expansion=True)
    f.write_text(
        json.dumps(
            dict(schema=SCHEMA, cases=[dict(id="p102365", day="1986-10-28", docket="84도693")])
        )
    )
    with pytest.raises(ValueError, match="changed"):
        load_cases(f, expansion=True)


def test_concept_search_preserves_opposites_but_excludes_unsafe_units():
    from law_rag.reasoning.exam_retrieval import ConceptGrounding

    body = "검사가 공소를 제기할 수 있다."
    g = ConceptGrounding(
        engine(source("a", body), source("b", body, "2020-09-27"), source("c", body + " 별개의견"))
    )
    row = ["공소제기?", "검사가 기소할 수 없다.", "무관", "보류", "기타"]
    assert [x["id"] for x in g.search(row)] == ["a"]
    assert "truth" not in g.search(row)[0]
    assert not g.search(["기타?"] + ["새로운 내용"] * 4)


def test_split_groups_matrix_count_and_ambiguous_context():
    from law_rag.reasoning.exam_composite import split

    passage = " ㄱ. 첫째 ㄴ. 둘째 ㄷ. 셋째 ㄹ. 넷째"
    groups = ["ㄱ, ㄴ", "ㄱ, ㄹ", "ㄴ, ㄷ", "ㄷ, ㄹ"]
    group = split(["옳지 않은 것만을 모두 고르면?" + passage, *groups])
    assert group.claims == ("첫째", "둘째", "셋째", "넷째")
    assert group.feasible([False, None, None, True]) == [1]
    matrix = split(
        [
            "옳은 것(○)과 옳지 않은 것(×)을 연결하면?" + passage,
            "○ / × / ○ / ○",
            "○○○○",
            "○○××",
            "××××",
        ]
    )
    assert matrix.feasible([True, False, None, None]) == [1]
    count = split(["옳지 않은 것의 개수는?" + passage, "1개", "2개", "3개", "4개"])
    assert count.feasible([False, True, None, False]) == [2, 3]
    assert not split(["옳은 것만을 모두 고르면?" + passage, "ㄱ, ㄱ", *groups[1:]]).patterns
    assert split(["고르면? ㄱ. 사유 ㄷ. 누락", *groups]).kind == "unparsed"
    parties = split(["고르면? <보기> 피고인 甲 –사례1 피고인 乙 –사례2", *groups])
    assert parties.claims == ("사례1", "사례2") and not parties.patterns


def test_scope_changes_counterexamples_and_conflicts():
    from law_rag.reasoning.exam_verification import verify_claim, decide
    import pytest

    text = "검사는 법원의 허가를 얻은 경우에 기록을 검토할 수 있다."
    u = source("a", text)
    e = engine(u)
    e.bank = SimpleNamespace(year=None)
    e.prove = lambda stem, claim: (
        [dict(rule="test", truth=True, sources=[dict(id="a")])]
        if claim.endswith("검토할수있다") and claim.startswith("검사는법원의허가를얻은경우에")
        else []
    )
    refs = Grounding(e).search(["질문?", text])
    changed = verify_claim(e, "", text.replace("검사는", "법원은"), refs)
    assert changed["truth"] is None and changed["comparisons"][0]["slots"]["actor"] == "different"
    assert verify_claim(e, "", text.replace("법원의 허가를 얻은 경우에", ""), refs)["truth"] is None
    opposite = text.replace("있다", "없다")
    assert verify_claim(e, "", opposite, refs)["truth"] is False
    e.prove = lambda *_: [dict(rule="test", truth=True, sources=[dict(id="a")])]
    conflict = verify_claim(e, "", opposite, refs)
    assert conflict["conflict"] and decide(conflict, 2) is None
    with pytest.raises(ValueError, match="source mismatch"):
        verify_claim(e, "", text, [dict(refs[0], hash="wrong")])


def test_verified_group_elimination_preserves_unknowns():
    from law_rag.reasoning.exam_verification import assess, decide

    e = engine(source("a", "합성 근거"))
    e.prove = lambda stem, body: (
        [dict(rule="test", truth=body == "첫째", sources=[dict(id="a")])]
        if body in ("첫째", "넷째")
        else []
    )
    row = [
        "옳은 것만을 모두 고르면? ㄱ. 첫째 ㄴ. 둘째 ㄷ. 셋째 ㄹ. 넷째",
        "ㄱ, ㄴ",
        "ㄱ, ㄹ",
        "ㄴ, ㄷ",
        "ㄷ, ㄹ",
    ]
    review = assess(row, e, [])
    assert decide(review, 3) == 1
    assert [x["truth"] for x in review["checks"]] == [True, None, None, False]


def test_hosted_dual_run_is_opt_in_bounded_and_lockable(monkeypatch, tmp_path):
    import pytest
    from tools import compare_hosted as h

    b = dict(year=2020, rows=[["질문?", "가", "나", "다", "라"]], overlaps=[])
    g = Grounding(engine())
    models = dict(openai="example", gemini="example")
    out = tmp_path / "trial"
    monkeypatch.setenv("OPENAI_API_KEY", "never-record-this")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    info = h.compare(b, g, models, out)
    assert info["calls_per_model"] == 1 and not out.exists() and "never-record" not in str(info)
    with pytest.raises(ValueError, match="allowance"):
        h.compare(b, g, models, out, enabled=True, cap=1)
    calls = []

    def mock(self, text):
        calls.append(self.config["provider"])
        return dict(status="ok", choice=1, input_tokens=20, output_tokens=1)

    monkeypatch.setattr(h.Hosted, "answer", mock)
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        h.compare(b, g, models, out, enabled=True, cap=2)
    assert not calls and not out.exists()
    monkeypatch.setenv("GEMINI_API_KEY", "never-record-this")
    lock = h.compare(b, g, models, out, enabled=True, cap=2)
    assert len(lock["runs"]) == 2 and set(calls) == set(models)
    assert all("never-record" not in path.read_text() for path in out.iterdir())


def test_archived_html_separates_labels_and_validates_score(monkeypatch):
    import pytest
    from hashlib import sha256
    from tools import prepare_grade7, score_grade7

    def page(which):
        table = '<td class="ans">②</td>' * 20
        options = "".join(
            "<li"
            + (' class="ok"' if m == which else "")
            + '><span class="m">'
            + m
            + "</span><span><p>항목"
            + str(i)
            + "</p></span></li>"
            for i, m in enumerate("①②③④")
        )
        return (
            table
            + "".join(
                f'<section class="card" id="q{n}"><h2>주제</h2><div class="qt"><p>질문{n}?</p></div><ol class="qc">{options}</ol><p>해설</p></section>'
                for n in range(1, 21)
            )
        ).encode()

    good, bad = page("②"), page("③")
    for html in (good, bad):
        for mod in (prepare_grade7, score_grade7):
            monkeypatch.setattr(mod, "PAGE", sha256(html).hexdigest())
        rows = prepare_grade7.questions(html)
        assert rows == [[f"질문{n}?", "항목0", "항목1", "항목2", "항목3"] for n in range(1, 21)]
        if html == good:
            assert score_grade7.sheet(html) == [2] * 20
        else:
            with pytest.raises(ValueError, match="disagree"):
                score_grade7.sheet(html)
    with pytest.raises(ValueError, match="unrecognized"):
        prepare_grade7.questions(b"other")


def test_integrated_replay_and_scoring_fail_closed(tmp_path, monkeypatch):
    import pytest
    from law_rag.reasoning.exam_live import RUNTIME, SHA256, digest, prompt
    from tools.verify_exam import prediction, lock
    from tools import score_grade7
    from law_rag.reasoning.exam_composite import CompositeGrounding

    text = "검사가 공소를 제기할 수 있다."
    e = engine(source("a", text))
    e.prove = lambda *_: []
    e.bank = SimpleNamespace(year=None)
    g = CompositeGrounding(e)
    b = dict(
        year=2020,
        overlaps=[1],
        rows=[["질문?", text, "나", "다", "라"], ["기타?", "가", "나", "다", "라"]],
    )

    def infer(s):
        return dict(logits=[0, 0, 2, 0], tokens=20, prompt=digest(s))

    direct = dict(
        batch=digest(b),
        runtime=RUNTIME,
        weights=SHA256,
        threads=8,
        records=[infer(prompt(r)) for r in b["rows"]],
    )
    run = prediction(b, direct, g, SimpleNamespace(infer=infer))
    assert lock(run)["retrieved"] == 1
    assert prediction(b, direct, g, replay=run) == run
    assert score_grade7.metrics(b, run, [1, 3], [1])["scores"]["integrated"]["correct"] == 1
    run["records"][0]["integrated"] = 2
    with pytest.raises(ValueError, match="audit failed"):
        prediction(b, direct, g, replay=run)
    with pytest.raises(ValueError, match="wrong batch"):
        score_grade7.score(b, run, {}, tmp_path / "never-open")
    run["records"][0]["inference"]["prompt"] = "wrong"
    with pytest.raises(ValueError, match="invalid grounded"):
        prediction(b, direct, g, replay=run)


def test_relative_question_does_not_assume_every_other_option_is_false():
    from law_rag.reasoning.exam_verification import assess, decide

    e = engine(source("a", "합성 근거"))
    e.prove = lambda *_: [dict(rule="test", truth=True, sources=[dict(id="a")])]
    review = assess(["가장 적절한 것은?", "하나", "둘", "셋", "넷"], e, [])
    assert not review["conflict"] and review["rule_choice"] is None
    assert decide(review, 3) == 3


def test_omitted_topic_retrieves_shared_statute_without_asserting_party_facts():
    from law_rag.reasoning.exam_composite import CompositeGrounding

    u = Unit(
        "cpa.synthetic",
        "1",
        "사건기록의 복사",
        "기록에 관한 허가를 받은 경우에 한하여 복사할 수 있다.",
        "l0001",
        "2019-01-01",
        "new",
    )
    row = [
        "사건기록 복사가 필요한 사람을 고르면? 甲 –기록에 관한 허가를 받은 경우 乙 –허가를 받지 않은 경우",
        "甲",
        "乙",
        "둘 다",
        "없음",
    ]
    g = CompositeGrounding(engine(u))
    result = g.diagnose(row)
    assert result["hits"][0]["scope"] == "shared"
    assert not any(x["status"] == "hit" for x in result["options"])
