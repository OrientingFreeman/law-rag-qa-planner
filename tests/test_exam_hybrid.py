import json
from types import SimpleNamespace
import pytest
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_composite import CompositeGrounding


def unit(key, body):
    return Unit(key, key, "", body, "p12345", "2019-01-01", "precedent_review")


def engine(units):
    return SimpleNamespace(day="2020-09-26", sources={u.key: u for u in units})


def test_trace_separates_recall_ranking_and_budget():
    a, b = "증거보전절차와 증인신문 " * 25, "항소심판결과 상소이유 " * 28
    g = CompositeGrounding(engine([unit("a", a), unit("b", b)]))
    trace = g.diagnose(["질문?", a, b, "없는 자료", "X"])
    assert [o["status"] for o in trace["options"]] == ["hit", "budget", "miss", "miss"]
    assert trace["options"][1]["rejected"] == ["character_budget"]
    assert trace["options"][3]["rejected"] == ["no_overlap"]
    for o in trace["options"]:
        t = o["trace"]
        assert t["recalled"] == sum(
            t[k] for k in ("outside_shortlist", "weak_overlap", "below_threshold", "qualified")
        )
    assert "증거보전" not in json.dumps(trace, ensure_ascii=False)


def test_budget_fallback_sharing_and_whole_units():
    from law_rag.reasoning.exam_budget import pack, render

    row = ["질문?", "하나", "둘", "셋", "넷"]
    s = engine(
        [unit("a", "가" * 500), unit("b", "제외하는 경우를 보존한다."), unit("c", "나" * 15)]
    ).sources
    r = pack(
        row,
        "2020-09-26",
        s,
        [[(1, "a"), (0.4, "b")], [(0.5, "b")], [(0.8, "c")], []],
        len,
        extra=130,
    )
    assert r["assigned"] == {0: "b", 1: "b", 2: "c"}
    assert r["used_tokens"] <= r["ceiling"] and len(r["hits"]) == 2
    assert s["b"].text in render(row, r["hits"], s, "2020-09-26")
    with pytest.raises(ValueError):
        pack(row, "2020-09-26", s, [], len, context=10)
    with pytest.raises(ValueError):
        pack(row, "2018-09-26", s, [[(1, "a")]], len)


def test_case_import_deduplicates_and_respects_changed_dockets(tmp_path):
    from law_rag.reasoning.exam_library import collect, extend_cases, load_cache, fingerprint

    row = dict(
        법원명="대법원",
        사건번호="2011도998877",
        선고일자="20111230",
        판시사항="쟁점",
        판결요지="검토용 판단",
        참조조문="형사소송법",
        참조판례="",
        판례정보일련번호="998877",
    )
    docs = collect(
        [dict(row, 판결요지="별개의견"), dict(row, 판시사항="[1] 첫째 [2] 둘째"), row, row]
    )
    assert len(docs) == 1 and docs["p998877"]["rows"]["1"]["text"] == "검토용 판단"
    file = tmp_path / "docs"
    file.write_text("{}")
    with pytest.raises(ValueError):
        load_cache(file, fingerprint(docs))
    case = docs["p998877"]
    e = engine([])
    e.changed = set()
    extend_cases(e, {**docs, "p800000": dict(case, day="2021-01-01", changed=[row["사건번호"]])})
    assert list(e.sources) == ["p998877.1"]
    e.changed.add(row["사건번호"])
    extend_cases(e, docs)
    assert not e.sources


def test_edition_selection_stops_at_cutoff_without_resurrecting_deleted_rules():
    from law_rag.reasoning.exam_editions import supplements

    def edition(key, day, text):
        return dict(id=key, day=day, rows={"2-1.1": text}, law="005988", titles={"2-1": "예시"})

    docs = {
        "l1": edition("l1", "2020-01-01", "당시 규칙"),
        "l2": edition("l2", "2020-09-27", "개정 규칙"),
        "l3": edition("l3", "2021-05-01", "삭제"),
    }
    assert not list(supplements(docs, "2019-12-31"))
    (u,) = supplements(docs, "2020-09-26")
    assert u.text == "당시 규칙" and u.ref == "형사소송규칙 제2조의1 제1항"
    assert next(supplements(docs, "2020-09-27")).previous == ("l1",)
    assert not list(supplements(docs, "2021-05-01"))


def test_queries_keep_negation_and_do_not_use_neighboring_propositions():
    from law_rag.reasoning.exam_queries import expand

    q = expand("검사가 구속된 경우에 대한 설명으로 옳은 것은? ㄱ. 다른 명제", "기소할 수 없다.")
    assert q.actor == "검사가" and q.original == "기소할 수 없다."
    assert "다른 명제" not in q.contextual
    assert any("공소제기" in s for s in q.alternatives)
    assert all("없다" in s for s in q.alternatives)
    assert not expand("검사가 또는 법원이 판단할 사항?", "해당한다").actor


def test_bm25_normalizes_legal_phrases_and_ranks_rare_terms():
    from law_rag.reasoning.exam_hybrid import BM25

    b = BM25({"a": "법원의 판결", "b": "법원의 기소 관련 판결", "c": "항고인의 이의신청"})
    assert max(b.rank("공소제기 관련 판결").items(), key=lambda x: x[1])[0] == "b"
    assert b.rank("") == {}


def test_hybrid_cache_checks_order_and_bytes(tmp_path):
    np = pytest.importorskip("numpy")
    from law_rag.reasoning.exam_hybrid import matrix

    cache = tmp_path / "vectors"
    encoder = SimpleNamespace(encode=lambda xs: np.ones((len(xs), 384)))
    a = matrix(["a", "b"], encoder, cache)
    assert np.allclose(a, matrix(["a", "b"], None, cache))
    with pytest.raises(ValueError, match="mismatch"):
        matrix(["b", "a"], None, cache)
    with np.load(cache) as data:
        saved = dict(data)
    saved["matrix"][0, 1] = 4
    with cache.open("wb") as f:
        np.savez(f, **saved)
    with pytest.raises(ValueError, match="mismatch"):
        matrix(["a", "b"], None, cache)


def test_cross_encoder_breaks_ties_without_assigning_truth():
    from law_rag.reasoning.exam_pair_rank import rerank
    from law_rag.reasoning.exam_queries import expand

    e = engine(
        [unit("a", "기록의 열람을 신청할 수 있다."), unit("b", "기록의 열람을 신청할 수 없다.")]
    )
    q = expand("질문?", "기록의 열람을 신청할 수 있다.")
    candidates = [dict(id=k, concept=0.5, bm25=0.5, dense=0.8, fusion=0.8) for k in e.sources]
    r = rerank(q, candidates, e.sources, SimpleNamespace(score=lambda _: [-4, 4]))
    assert r[0]["id"] == "b" and r[0]["accepted"] and "truth" not in r[0]
    with pytest.raises(ValueError):
        rerank(q, candidates, e.sources, SimpleNamespace(score=lambda _: [float("nan"), 0]))


def test_hybrid_plan_is_reproducible_and_does_not_expose_claims():
    np = pytest.importorskip("numpy")
    from law_rag.reasoning.exam_pair_rank import HybridGrounding
    from law_rag.reasoning.exam_hybrid import HybridIndex
    from tools.compare_exam import plan
    from tools.hybrid_exam import diagnostics

    txt = "기록의 열람을 신청할 수 있다."
    e = engine([unit("k", txt), unit("q", "다른 근거")])
    e.bank = SimpleNamespace(edition=None)
    encoder = SimpleNamespace(encode=lambda xs: np.ones((len(xs), 384)))
    b = dict(rows=[["옳은 것은?", txt, "X", "Y", "Z"]], year=2020, overlaps=[])
    g = HybridGrounding(
        e, HybridIndex(e, encoder), SimpleNamespace(score=lambda pairs: [-5] * len(pairs)), len
    )
    report = diagnostics(b, g)
    assert txt not in json.dumps(report, ensure_ascii=False)
    assert report["option_status"] == {"hit": 1, "miss": 3}
    hits = report["records"][0]["hits"]
    assert plan(b, g)[0][2] == hits
    hits[0]["id"] = "altered"
    with pytest.raises(ValueError):
        g.render(b["rows"][0], hits)
    e.sources["k"] = unit("k", "변경")
    with pytest.raises(ValueError):
        plan(b, g)


def test_paired_counts_new_errors_and_omits_overlaps():
    from tools.score_hybrid import paired

    before, after, keys = [1, 2, 3, 1], [2, None, 4, 1], [2, 2, 1, 1]
    assert paired(before, after, keys) == dict(fixed=[1], lost=[2], changed_wrong=[3])
    assert not paired(before, after, keys, [1])["fixed"]
    with pytest.raises(ValueError):
        paired(before, after, keys[:-1])


def test_audit_binds_options_to_actual_selected_sources():
    from tools.score_hybrid import check_audit

    hit = dict(id="a")
    option = dict(label="A", status="hit", ranked=[dict(id="a", accepted=True)], candidate="a")
    row = dict(kind="single", hits=[hit], options=[option], base_tokens=10, used_tokens=20)
    report = dict(batch="b", date="d", records=[row], retrieved=1, option_status={"hit": 1})
    record = dict(
        evidence=[hit],
        review=dict(kind="single", checks=[dict(label="A")]),
        inference=dict(tokens=20),
    )
    run = dict(batch="b", date="d", records=[record])
    assert check_audit(report, run) == {"hit": 1}
    option["ranked"][0]["accepted"] = False
    with pytest.raises(ValueError, match="unranked"):
        check_audit(report, run)
    option["ranked"][0]["accepted"] = True
    row["used_tokens"] = 861
    with pytest.raises(ValueError, match="budget"):
        check_audit(report, run)


def test_discovery_partial_response_never_becomes_cache(tmp_path, monkeypatch):
    from io import BytesIO
    from hashlib import sha256
    from tools import prepare_discovery as prep

    monkeypatch.setattr(prep, "urlopen", lambda url, timeout: BytesIO(url.encode()))
    path = tmp_path / "source"
    expected = sha256(b"complete").hexdigest()
    with pytest.raises(ValueError, match="could not verify"):
        prep.fetch(["truncated"], path, checksum=expected)
    assert not list(tmp_path.iterdir())
    prep.fetch(["bad", "complete"], path, checksum=expected)
    assert path.read_bytes() == b"complete"


def test_invalid_embeddings_are_not_persisted(tmp_path):
    np = pytest.importorskip("numpy")
    from law_rag.reasoning.exam_hybrid import matrix

    path = tmp_path / "cache.npz"
    for vectors in (np.zeros((1, 384)), np.ones((2, 384)), np.full((1, 384), np.nan)):
        with pytest.raises(ValueError):
            matrix(["a"], SimpleNamespace(encode=lambda xs: vectors), path)
        assert not path.exists()


def test_retrieval_changes_do_not_count_a_budget_recovery_as_unchanged():
    from tools.score_hybrid import retrieval_changes

    old = dict(label="A", status="budget", candidate="key")
    new = dict(old, status="hit", ranked=[{"id": "key"}])
    base = dict(batch="paper", date="day", miss_reasons={})
    original = dict(base, records=[dict(hits=[], options=[old])])
    report = dict(base, records=[dict(hits=[{"id": "key"}], options=[new])])
    run = dict(records=[dict(evidence=[])])
    change = retrieval_changes(run, original, report)
    assert change["same_source"] == 0 and change["first_rank"] == 1
    assert change["recovered_budget"] == [[1, "A"]]
    run["records"][0]["evidence"] = [{"id": "key"}]
    with pytest.raises(ValueError, match="baseline evidence"):
        retrieval_changes(run, original, report)


def test_checkpoints_are_prompt_and_control_specific(tmp_path):
    from tools.hybrid_exam import Checkpoints, digest

    seen = []

    def infer(text):
        seen.append(text)
        return dict(prompt=digest(text), tokens=3, logits=[1, 2, 3, 4])

    backend = SimpleNamespace(infer=infer)
    first = Checkpoints(backend, tmp_path, {"threads": 8})
    out = first.infer("a")
    assert Checkpoints(backend, tmp_path, {"threads": 8}).infer("a") == out
    first.infer("b")
    Checkpoints(backend, tmp_path, {"threads": 4}).infer("a")
    assert seen == ["a", "b", "a"]
    path = first.root / (digest("a") + ".json")
    entry = json.loads(path.read_text())
    entry["raw"]["tokens"] += 1
    path.write_text(json.dumps(entry))
    with pytest.raises(ValueError, match="checkpoint"):
        first.infer("a")


def test_saved_audit_rebuilds_identical_prompt_and_rejects_changes():
    from tools.hybrid_exam import AuditInputs, digest
    from law_rag.reasoning.exam_budget import render

    u = unit("k", "근거 본문")
    e = engine([u])
    row = ["질문?", "A", "B", "C", "D"]
    b = dict(rows=[row])
    hit = dict(id=u.key, ref=u.ref, day=u.day, hash=digest(u.text))
    report = dict(batch=digest(b), date=e.day, records=[dict(hits=[hit])])
    g = AuditInputs(b, e, report)
    assert g.render(row, g.search(row)) == render(row, [hit], e.sources, e.day)
    with pytest.raises(ValueError, match="different audit"):
        AuditInputs(dict(rows=[]), e, report)
    hit["day"] = "2030-01-01"
    with pytest.raises(ValueError, match="invalid saved evidence"):
        AuditInputs(b, e, report)


def test_regression_is_retrieval_only_and_covers_same_claims():
    from tools.score_hybrid import DATA

    old = json.loads((DATA / "exam_retrieval_regression.json").read_text())["composite"]
    new = json.loads((DATA / "exam_hybrid_regression.json").read_text())
    assert new["retrieval_only"] and "scores" not in new
    for k in ("date", "batch", "questions"):
        assert new[k] == old[k]
    assert sum(new["option_status"].values()) == sum(old["option_status"].values())
    assert new["option_status"]["miss"] == len(new["uncovered"])
    assert new["retrieved"] + len(new["missing"]) == new["questions"]


def test_stage104_results_are_bound_to_same_controls_and_retain_group_regression():
    from tools.score_hybrid import DATA, digest

    def read(name):
        return json.loads((DATA / ("exam_" + name + ".json")).read_text())

    old, new = read("grade7_lock"), read("hybrid_lock")
    before, metrics = read("grade7_metrics"), read("hybrid_metrics")
    after = metrics["evaluation"]
    assert metrics["baseline"] == old["run"] and after["lock_digest"] == digest(new)
    for key in ("batch", "direct_run", "date", "weights", "threads", "runtime", "checked"):
        assert new[key] == old[key]
    assert new["predictions"]["direct"] == old["predictions"]["direct"]
    assert sum(metrics["coverage"].values()) == new["checked"]
    for cohort, key in (("all", "changes"), ("distinct", "distinct_changes")):
        changes = metrics[key]
        a = before[cohort]["scores"]
        b = after[cohort]["scores"]
        assert a["direct"] == b["direct"]
        assert b["integrated"]["correct"] - a["integrated"]["correct"] == len(
            changes["fixed"]
        ) - len(changes["lost"])
    assert after["all"]["by_kind"]["group"] == {"questions": 4, "correct": 0}
    assert metrics["changes"]["lost"] == [16, 17, 20]
