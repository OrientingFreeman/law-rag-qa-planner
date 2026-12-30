from dataclasses import replace
import pytest
from law_rag.reasoning.doctrine_frames import extract, verify, common_principles
from law_rag.reasoning.doctrine_lineage import Timeline
from law_rag.reasoning.doctrine_topics import Topics
from types import SimpleNamespace
from law_rag.reasoning.doctrine_expansion import Expansion, control, flip
from law_rag.reasoning.doctrine_lineage import revision_notes
from law_rag.reasoning.doctrine_projection import SPLIT_CLAIM, identity_split
from law_rag.reasoning.rebuttal_search import Passage

TEXT = "신청이 있는 경우에는 법원은 지체 없이 신청인에게 결정문을 교부해야 한다."


def doc(text=TEXT, ref="2015도1", day="2016-01-01", **kwargs):
    d = dict(
        ref=ref,
        day=day,
        kind="판결",
        body="【이유】" + text,
        summary=text,
        refs="",
        articles="",
        issue="",
    )
    return d | kwargs


def test_191_raw_binding_and_material_scope():
    (x,) = extract("p1", doc())
    assert x.guards and x.standalone and x.mode == "의무"
    assert verify(x, doc())["id"] == x.key
    for invalid in [replace(x, text=x.effect), replace(x, guards=()), replace(x, day="1991-01-01")]:
        with pytest.raises(ValueError):
            verify(invalid, doc())
    assert not list(extract("p2", doc(body="【이유】" + TEXT + TEXT)))
    for suffix in (" 반대의견", " 보충의견"):
        assert not list(extract("p2", doc(body="【이유】" + TEXT + suffix)))
    assert not list(extract("p3", doc("이 사건에서 " + TEXT)))


def test_191_recurring_dockets_and_exceptions():
    (a,) = extract("p1", doc())
    (b,) = extract("p2", doc(ref="2016도2"))
    (c,) = extract("p3", doc(TEXT.replace("있는", "없는"), ref="2017도3"))
    assert not common_principles([a, a, c])
    assert list(common_principles([a, b, c]).values()) == [["2015도1", "2016도2"]]
    x = list(
        extract(
            "p4",
            doc(TEXT + " 다만, 동의가 없는 경우에는 법원은 신청인에게 관련 기록을 교부할 수 없다."),
        )
    )
    assert len(x) == 2 and not any(p.standalone for p in x) and x[1].exceptions


def edition(day, text):
    return dict(id=day, day=day, rows={"cpa.1.1": dict(text=text)})


def test_192_no_future_veto_or_link_and_no_majority_vote():
    docs = {
        "a": doc(),
        "b": doc(
            ref="2018도2", day="2018-11-22", body="2015도1 판결은 사안이 달라 적용되지 않는다."
        ),
        "c": doc(
            ref="2021도2", day="2021-01-01", kind="전원합의체 판결", body="2015도1 판결을 변경한다."
        ),
    }
    versions = [edition("2015-01-01", "x"), edition("2017-11-10", "x")]
    old = Timeline(docs, "2019-01-01", versions, {"2015도1": "2021-01-01"})
    assert old.neighbors["a"] == {"b"} and old.edges[0][4] == "distinguished"
    assert old.bridge("a", "cpa.1.1")
    new = Timeline(docs, "2021-01-01", versions, {})
    assert new.edges[-1][4:6] == ("change_review", "plenary")
    assert not new.bridge("a", "cpa.1.1")
    assert not Timeline(docs, "2019-01-01", versions + [edition("2017-01-01", "y")], {}).bridge(
        "a", "cpa.1.1"
    )
    assert not Timeline(docs, "2019-01-01", versions[1:], {}).bridge("a", "cpa.1.1")
    assert not Timeline({**docs, "dup": doc()}, "2019-01-01", versions, {}).bridge("a", "cpa.1.1")


def test_193_page_bound_positions_and_no_future_book():
    topics = Topics(
        Timeline({"p": doc()}, "2020-01-01", [], {}),
        {"cpa.318.1": SimpleNamespace(day="2017-01-01", ref="318")},
    )
    assert topics.tree["agreement.counsel"]["targets"] == ["cpa.318.1"]
    assert (
        topics.lookup("피고인의 명시적 반대에도 변호인이 증거동의를 하였다.")["role"]
        == "search_only"
    )
    data = dict(
        schema_version="0.1.0",
        manifest=dict(
            document_id="local",
            title="예시",
            edition="1",
            source_type="authored_fixture",
            rights_status="authored",
            page_start=1,
            page_end=1,
        ),
        pages=[
            dict(
                page_number=1,
                printed_page_label="1",
                text="통설은 형사소송법 제318조의 취지를 설명한다. 소수설은 예외를 인정한다. 필자는 원칙을 강조한다. 대법원 2015도1 판결을 검토한다.",
            )
        ],
    )
    meta = dict(author="테스트", chapters={1: "증거"})
    with pytest.raises(ValueError):
        topics.ingest(data, "2021-01-01", **meta)
    topics.ingest(data, "2019-01-01", **meta)
    rows = topics.book.rows
    assert [r["position"] for r in rows] == [["통설"], ["소수설"], ["author"], ["precedent"]]
    assert rows[-1]["targets"] == ["p"] and rows[0]["facets"] == ["purpose"]
    assert "agreement.counsel" in rows[0]["nodes"] and all(
        "truth" not in r and "text" not in r for r in rows
    )


def engine(d, key, text):
    row = edition("2014-03-02", text)
    row["rows"][key] = row["rows"].pop("cpa.1.1")
    t = Timeline({"p1": d}, "2019-01-01", [row], {})
    law = Passage(key, text, row["id"], key.split(".")[1], row["day"], "statute", "binding")
    return Expansion(t, SimpleNamespace(day=t.day, units={key: law}, authorized=lambda k: True))


def test_192_revision_bridge_requires_a_dated_matching_paragraph():
    d = edition("2018-01-01", TEXT)
    d["rows"]["cpa.1.1"]["title"] = "테스트"
    raw = f"제1조(테스트)①{TEXT}&lt;개정 2001. 6. 7.&gt;"
    notes = revision_notes(raw, d)
    assert not revision_notes(raw.replace("신청인", "대리인"), d)
    t = Timeline({"p": doc()}, "2019-01-01", [d], {}, notes)
    assert t.bridge("p", "cpa.1.1")["revision"]["day"] == "2001-06-07"
    notes["cpa.1.1"]["hash"] = "changed"
    assert t.bridge("p", "cpa.1.1") is None


def test_194_registration_from_scratch_order_and_replay():
    source = "피고인이 공소사실에 대하여 검사가 신문을 할 때에는 공소사실을 전부 사실과 다름없다고 진술하였으나 재판장이 신문을 할 때에는 범의를 부인하였다면 그 공소사실은 간이공판절차에 의하여 심판할 대상이 아니다."
    candidate = source.replace("대상이 아니다", "대상에 해당한다")
    e = engine(
        doc(source, articles="형사소송법 제286조의2"),
        "cpa.286-2.0",
        "공소사실에 대한 자백을 검토한다.",
    )
    stages, report = e.propose(candidate, [])
    assert not any(stages[:3]) and len(stages[-1]) == 1
    p = stages[-1][0]
    assert p["truth"] is False and report["registered"] == list(e.registry)
    assert e.propose(source, [])[0][-1][0]["truth"] is True
    assert len(e.registry) == 1
    for wrong in ("재판장이", "변호인이"):
        assert not e.propose(candidate.replace("검사가", wrong), [])[0][-1]
    with pytest.raises(ValueError):
        e.verify(source, p)
    with pytest.raises(ValueError):
        e.verify(candidate, dict(p, truth=True))
    e.time.docs["p1"]["body"] += " "
    with pytest.raises(ValueError):
        e.verify(candidate, p)


def test_194_binding_rejects_changed_roles_and_incomplete_sources():
    s = "포괄일죄인상습범으로공소제기된X범죄사실과동일성이인정되는Y범죄사실이추가로발견되었고XY범죄사이에이들과동일성이인정되는Z범죄사실에대한유죄의확정판결이있는경우검사는공소장변경절차에의하여Y범죄사실을공소사실로추가할수없다"
    assert SPLIT_CLAIM.fullmatch(s) and SPLIT_CLAIM.fullmatch(flip(s))
    for wrong in (
        s.replace("XY", "YX"),
        s.replace("유죄", "무죄"),
        s.replace("하여Y", "하여Z"),
        s.replace("검사", "피고인"),
    ):
        assert not SPLIT_CLAIM.fullmatch(wrong)
    assert not identity_split([], s)
    assert not identity_split([None] * 3, s.replace("Z", "Y"))
    assert not control(s, lambda x: (True, {}))


def test_194_shared_subject_and_both_atomic_spans():
    premise = "신청인은 서류를 제출할 수 있다."
    claim = "관련 서류는 기초 자료가 될 수 있고 다시 제출할 필요가 없다."
    prefix = premise[:-2] + "는 것이므로 "
    cited = "형사소송법 제1조 제1항"
    d = doc(prefix + claim, articles=cited, body="【이유】" + prefix + "(" + cited + ")" + claim)
    e = engine(d, "cpa.1.1", premise)
    path = e.propose(claim, [])[0][-1][0]
    a, b = path["trace"][0]["atoms"]
    assert a["subject"] == b["subject"] and a["reasons"][1] == b["reasons"][0]
    for wrong in (
        claim.split("있고")[0] + "있다.",
        claim.replace("없다", "있다"),
        claim.replace("관련", "모든"),
    ):
        assert not e.propose(wrong, [])[0][-1]
    assert not engine(d, "cpa.1.1", premise.replace("있다", "없다")).propose(claim, [])[0][-1]


def test_194_grading_rejects_unregistered_predictions_before_loading_keys(tmp_path, monkeypatch):
    from tools import score_doctrine194 as scorer

    lock = tmp_path / "pinned"
    lock.write_text("{}", encoding="utf8")
    (tmp_path / "lock194").write_text('{"wrong":1}', encoding="utf8")
    monkeypatch.setattr(scorer, "LOCK", lock)
    monkeypatch.setattr(scorer, "batch", lambda *_: pytest.fail("grading started"))
    with pytest.raises(ValueError, match="unregistered"):
        scorer.score(tmp_path, tmp_path)


def test_194_whole_principle_requires_complete_scope_and_statute():
    source = "형사소송법 제1조 제1항에 따라 신청이 있는 경우 법원은 지체 없이 서류를 제출해야 한다."
    e = engine(doc(source), "cpa.1.1", "법원은 신청에 따라 서류를 제출한다.")
    assert e.propose(source, [])[0][-1][0]["truth"] is True
    for wrong in ("신청이 없는 경우", "신청이 있는 경우에만", ""):
        assert not e.propose(source.replace("신청이 있는 경우", wrong), [])[0][-1]
    assert not engine(doc(source), "cpa.2.1", TEXT).propose(source, [])[0][-1]
    assert not engine(doc(source, kind="전원합의체 판결"), "cpa.1.1", TEXT).propose(source, [])[0][
        -1
    ]


def test_194_published_replay_and_strict_coverage():
    from tools.run_doctrine194 import LOCK, DATA, STAGES, read, code, digest, base, PIN, NOTES_PIN

    lock = read(LOCK)
    report = read(DATA / "exam_doctrine194_scores.json")
    assert lock["code"] == code() and digest(lock) == report["lock"]
    assert lock["previous"] == digest(read(base.LOCK))
    assert lock["court"] == PIN and lock["revisions"] == NOTES_PIN
    assert set(lock["predictions"]) == set(report["years"]) == {"2019", "2020"}
    assert report["overall"]["190"] == read(DATA / "exam_joint190_scores.json")["overall"]["190"]
    for stage in STAGES:
        row = report["overall"][str(stage)]
        assert (row["questions"], row["claims"]) == (40, 159)
        assert row["answered"] <= row["unresolved_per_question"]["0"]
        assert row["confirmed"] == 159 - sum(
            int(k) * v for k, v in row["unresolved_per_question"].items()
        )
    assert report["transitions"]["190-194"] == dict(shared=79, added=3, reversed=0, lost=0)
    assert report["overall"]["194"]["agreement"]["correct"] == 82
