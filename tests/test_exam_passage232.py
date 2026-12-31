import pytest
from law_rag.reasoning.passage_query import query, articles, digest


def test_227_single_query_bound_to_elements():
    s = "형사소송법 제266조의4에 따라 항소심에서 검사는 열람·등사를 신청할 수 없다."
    q = query(s)
    assert q.cited == ("266-4",) and not set(q.related) & set(q.cited)
    assert {"항소심", "검사"} <= set(q.elements)
    assert q.effect == "permission" and "열람등사" in q.topics
    assert q.identity == digest(s) and q.trace() != query(s.replace("없다", "있다")).trace()
    assert query(s) == q


def test_227_inferred_references_are_never_citations():
    q = query("자백은 보강증거가 될 수 없다.")
    assert not q.cited and "310" in q.related
    assert articles("제12조의3 및 제12조") == {"12-3", "12"}
    with pytest.raises(ValueError):
        query("‘열린 인용문")


from law_rag.reasoning.passage_rank import Index, fuse
from tools.embed_passage232 import blocks


def case(text, day="2010-01-01", issue="증거능력", summary="", refs="형사소송법 제310조"):
    return dict(
        day=day,
        body="【이 유】" + text,
        issue=issue,
        summary=summary,
        articles=refs,
        kind="판결",
        ref="2009도1",
        refs="",
    )


def test_228_no_future_document_frequency_or_neighbor_influence():
    q = query("피고인의 자백에 대한 보강증거가 될 수 없다.")
    docs = {"a": case(q.text), "b": case("관련 없는 문서")}
    day = "2019-01-01"
    today = {"a": 0.8, "b": 0.1}
    first = Index(docs, [q]).rank(q, day, today)
    docs["future"] = case(q.text * 15, "2021-01-01")
    second = Index(docs, [q, query("신청할 수 있다.")]).rank(q, day, today)
    assert first == second and all(arm[0] == "a" for arm in first.values())
    assert list(blocks(docs, [day, "2022-01-01"])) == [["a", "b"], ["future"]]
    with pytest.raises(ValueError):
        Index(docs, [q]).rank(q, day, dict(today, future=1))
    assert fuse((["x", "x", "y"], 1), (["y"], 1))[0] == "y"


from law_rag.reasoning.passage_sections import partition, by_number


def test_229_separate_claims_and_court():
    d = case(
        "검사는 증거라고 주장한다. 원심은 이를 인정하였다. 기록에 의하면 다음 사실을 알 수 있다. 신청한 경우 인정된다. 이 사건에서는 기각한다.",
        issue="[1] 판단 [2] 다른 판단",
        summary="[1] 법리 [2] 제2법리",
    )
    parts = partition(d)
    body = [x for x in parts if x.field == "body"]
    assert [p.role for p in body] == ["party", "lower", "facts", "doctrine", "application"]
    assert (
        by_number(parts, "summary", 2).raw(d) == "제2법리" and by_number(parts, "issue", 3) is None
    )
    assert "".join(x.raw(d) for x in body) == d["body"].split("】")[1]
    with pytest.raises(ValueError):
        body[0].raw(dict(d, body="X" + d["body"]))
    for bad in (
        dict(d, body=d["body"] + "【이유】"),
        dict(d, kind="전원합의체"),
        dict(d, body=d["body"] + " 반대의견"),
    ):
        assert not any(p.field == "body" for p in partition(bad))


from law_rag.reasoning.passage_rules import extract


def test_230_boundaries_and_exceptions():
    q = query("신청한 경우 보강증거가 될 수 없다.")
    d = case(
        "보강증거가 된다고 주장한다. 신청한 경우 보강증거가 될 수 없다 .\n다만 특별한 사정은 제외한다.",
        issue="신청한 경우 보강증거 여부",
    )
    (rule,) = extract(d, partition(d), q)
    assert rule.guards and rule.limits and [p.number for p in rule.reasons] == [1, 2]
    assert len(rule.trace(d)["spans"]) == 4
    for bad in (
        dict(d, articles="[1] 형사소송법 제310조"),
        dict(d, issue=d["issue"] + " 사례"),
        dict(d, body="【이유】 원심은 신청한 경우 보강증거가 된다고 하였다."),
    ):
        assert not list(extract(bad, partition(bad), q))


from law_rag.reasoning.passage_review import Review
from law_rag.reasoning.passage_continuity import continuous
from law_rag.reasoning.doctrine_lineage import Timeline


def edition(date="2009-01-01", s="규정"):
    return dict(day=date, id=date, rows={"cpa.452.0": dict(text=s)})


def test_231_history_ties_and_reversions():
    verify = lambda history: continuous(history, "452.0", "2010-01-01", "2019-03-01")
    assert verify([edition()])
    for date in ["2009-01-01", "2015-01-01"]:
        assert not verify([edition(), edition(date, "변경"), edition("2018-01-01")])
    assert not verify([edition("2015-01-01")])


def service():
    return case(
        "약식명령은 그 재판서를 피고인에게 송달함으로써 효력이 발생하고 변호인이 있는 경우라도 반드시 변호인에게 약식명령 등본을 송달해야 하는 것은 아니다.",
        issue="반드시 변호인에게 약식명령 등본을 송달해야 하는지 여부(소극)",
        refs="형사소송법 제452조",
    )


def test_231_scope_polarity_and_authority():
    s = "변호인이 있는 경우에는 변호인에게 약식명령 등본을 송달해야 "
    d = service()

    def run(t, doc=d, extra=None):
        tl = Timeline({"a": doc, **(extra or {})}, "2019-01-01", [], {})
        return Review(tl, [edition()]).review(query(t), ["a"])[0]

    for end, result in [("한다", False), ("하는 것은 아니다", True)]:
        (p,) = run(s + end)
        assert p["truth"] is result and p["trace"][0]["evidence"]["spans"]
    for t in (
        s + "할 수 있다",
        s + "한다. 다만 예외가 있다.",
        s.replace("변호인에게", "검사에게") + "한다",
    ):
        assert not run(t)
    for bad in (
        dict(d, body=d["body"] + " 다만 예외가 있다."),
        dict(d, body=d["body"].replace("아니다", "맞다")),
        dict(d, articles="형사소송법 제453조"),
    ):
        assert not run(s + "한다", bad)
    opposite = dict(d, ref="2008도1", issue=d["issue"].replace("소극", "적극"))
    assert not run(s + "한다", extra={"b": opposite})


from tools.run_passage232 import verify, ARMS
from law_rag.reasoning.passage_links import BRIDGES


def test_232_search_replay_identity():
    q = query("보강증거가 될 수 있다.")
    row = dict(query=q.trace(), ranks={arm: ["a"] for arm in ARMS})
    s = dict(day="2019-01-01", manifest=digest({}), results={"q": row})
    verify(s, {}, s["day"], {"q": q})
    with pytest.raises(ValueError):
        verify(s, {}, s["day"], {"q": query("보강증거가 될 수 없다.")})
    row["ranks"]["dense"] *= 2
    with pytest.raises(ValueError):
        verify(s, {}, s["day"], {"q": q})


@pytest.mark.parametrize(
    "name,premise,yes,no,guard",
    [
        (
            "amendment_on_remand",
            "상고심에서원심판결을파기하고사건을항소심에환송한경우에공소사실의동일성이인정되면공소장변경이",
            "가능하다",
            "불가능하다",
            "동일성이인정되면",
        ),
        (
            "mandatory_counsel",
            "필요적변호사건에서제1심공판절차에서변호인없이이루어진피고인신문과증거조사등소송행위는",
            "효력이없다",
            "유효하다",
            "변호인없이",
        ),
        (
            "repeated_confession",
            "피고인이범행을자인하는것을들었다는피고인아닌자의진술은피고인의자백의보강증거로될수",
            "있다",
            "없다",
            "들었다는",
        ),
        (
            "disclosure_appeal",
            "법원이검사에게수사서류등의열람·등사또는서면의교부를허용할것을명한결정에대하여검사가즉시항고를할수",
            "있다",
            "없다",
            "허용할것을",
        ),
    ],
)
def test_232_grammar_consumes_guards(name, premise, yes, no, guard):
    (a,) = [a for a in BRIDGES if a.name == name]
    assert a.assertion(premise + yes)[0] and not a.assertion(premise + no)[0]
    assert not a.assertion(premise.replace(guard, "") + yes)
    assert not a.assertion(premise + yes + "고볼수없다")


def test_232_frozen_report():
    from tools.run_passage232 import DATA, LOCK, base, read, code
    from tools.score_passage232 import RELEVANCE

    lock = read(LOCK)
    report = read(DATA / "exam_passage232_scores.json")
    assert lock["code"] == code() and lock["baseline"] == digest(read(base.LOCK))
    assert report["lock"] == digest(lock) and lock["role"] == "development"
    assert digest(read(DATA / "exam_passage232_relevance.json")) == RELEVANCE
    assert set(lock["searches"]) == set(lock["predictions"]) == {"2019", "2020"}
    for name, data in report["overall"].items():
        assert data["answered"] == data["unresolved_per_question"]["0"]
        for field in ("correct", "answered", "confirmed", "claims", "questions"):
            assert data[field] == sum(row[name][field] for row in report["years"].values())
    delta = report["transitions"]["226-232"]
    assert delta["lost"] == delta["reversed"] == 0
    assert delta["added"] == sum(
        item["counts"]["proved"] for item in report["diagnostics"].values()
    )
    for hits in report["retrieval"]["hits"].values():
        assert hits["1"] <= hits["5"] <= hits["20"] <= report["retrieval"]["references"]
