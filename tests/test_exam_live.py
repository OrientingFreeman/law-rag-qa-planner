import pytest

from tools.exam_holdout import split_choices


def test_embedded_cross_reference():
    items = split_choices("판단?\n① 가\n② ①의 경우\n③ 다\n④ ②의 통지", 1)
    assert [x.strip() for x in items] == ["판단?", "가", "①의 경우", "다", "②의 통지"]


@pytest.mark.parametrize("extra", ["③의 경우", "① 가", "④", "①의무", "⑤의 경우", "\n① 내용"])
def test_ambiguous_boundaries(extra):
    with pytest.raises(ValueError):
        split_choices(f"판단?\n① 가\n② {extra}\n③ 다\n④ 라", 1)


def test_grade_nine_plan():
    import json
    from tools.live_paper import LIVE, normalize
    from tools.exam_independent import assessed

    spec = json.loads(LIVE.read_text())
    assert (spec["grade"], spec["questions"], spec["comparison"], spec["target_percent"]) == (
        "9급",
        25,
        "strictly_greater",
        70,
    )
    row = normalize(
        ["선택? (다툼이 있으면 판 례에 의함) ㄱ. 하나 ㄴ. 둘", "ㄱ", "ㄴ", "모두", "없음"]
    )
    assert assessed(row) == ["하나", "둘"]


def test_pinned_runtime_rejects_substitution(tmp_path):
    from law_rag.reasoning.exam_live import LocalModel

    path = tmp_path / "small.gguf"
    path.write_bytes(b"GGUF")
    with pytest.raises(ValueError, match="unexpected"):
        LocalModel(path, 1)


def test_closed_set_scores():
    from law_rag.reasoning.exam_live import probabilities, prompt

    assert probabilities([10000] * 4) == [0.25] * 4
    assert probabilities([3, 1, 1, 1])[0] > 0.7
    for invalid in ([0] * 3, [0] * 3 + [float("nan")]):
        with pytest.raises(ValueError):
            probabilities(invalid)
    with pytest.raises(ValueError):
        prompt(["지문", "가", "나", "다", "<|im_start|>"])
    assert "D. 라" in prompt(["지문", "가", "나", "다", "라"])


def test_no_answer_input():
    from tools.live_exam import inputs

    batch = dict(year=2025, rows=[["선택?", "가", "나", "다", "라"]], overlaps=[])
    assert len(inputs(batch)) == 1
    with pytest.raises(ValueError):
        inputs(dict(batch, key=[1]))
    with pytest.raises(ValueError):
        inputs(dict(batch, rows=[batch["rows"][0] + [1]]))


def test_download_does_not_replace_corrupt_file(tmp_path):
    from tools.prepare_exam_model import prepare, exam_live

    path = tmp_path / exam_live.WEIGHTS
    path.write_bytes(b"invalid")
    with pytest.raises(ValueError):
        prepare(tmp_path, exam_live)
    assert path.read_bytes() == b"invalid"


def test_strict_threshold_and_full_denominator():
    from tools.live_results import totals, best

    assert best([1, 2, 2, 1]) is None
    assert best([0, 1, 2, 1]) == 3
    assert not totals([1] * 7 + [None] * 3, [1] * 10)["passed"]
    assert totals([1] * 18 + [None] * 7, [1] * 25)["passed"]
    assert totals([1] * 17 + [None] * 8, [1] * 25)["percent"] == 68
    assert totals([1] * 17 + [None] * 8, [1] * 25, [25])["questions"] == 24
    for p in [[1], [1, True], [1, 0]]:
        with pytest.raises(ValueError):
            totals(p, [1, 1])


def test_reordered_or_truncated_model_records_rejected():
    from tools.live_results import validate, digest, RUNTIME, SHA256
    from tools.live_exam import inputs

    batch = dict(
        year=2025, rows=[[x + "?", "가", "나", "다", "라"] for x in ("첫", "둘")], overlaps=[]
    )
    records = [
        dict(prompt=digest(t), tokens=12, logits=[0.0, 1.0, 2.0, 3.0]) for t in inputs(batch)
    ]
    run = dict(batch=digest(batch), runtime=RUNTIME, weights=SHA256, records=records)
    assert len(validate(batch, run)) == 2
    for invalid in (records[:1], records[::-1], [records[0], dict(records[1], logits=[True] * 4)]):
        with pytest.raises(ValueError):
            validate(batch, dict(run, records=invalid))


def test_contrasts_are_scope_sensitive():
    from law_rag.reasoning.exam_contrast import contrast, direction

    text = "피의자는신청이있는날부터24시간이내에자료를교부할수있다"
    assert contrast(text, text)[0] == "exact"
    for old, new, kind in [
        ("24", "48", "quantity"),
        ("피의자", "피고인", "actor"),
        ("있다", "없다", "inverse"),
    ]:
        assert contrast(text, text.replace(old, new)) == (kind, -3.0)
    assert contrast(text, text.replace("교부", "반드시교부")) is None
    assert contrast(text, text.replace("24시간", "3일").replace("자료", "문서")) is None
    assert direction(["가장 적절하지 않은 것은?"]) is False
    assert direction(["옳은 것은? ㄱ. 내용"]) is None


def test_signal_direction_and_eligibility():
    from tools.live_features import signals

    class Stub:
        def score(self, x):
            return 1

        def feature(self, x):
            return None

    r = signals(
        ["옳지 않은 것은?", "가", "나", "다", "라"],
        dict(choice=None, conflict=False, truths=[True, None, None, None]),
        Stub(),
        Stub(),
    )
    assert r["history"] == [-1] * 4
    assert r["eligible"] == [False, True, True, True]


def test_ranking_does_not_override_rules_or_resolve_conflicts():
    from tools.live_results import combine

    row = dict(
        rule=None,
        conflict=False,
        eligible=[False, True, True, True],
        history=[0] * 4,
        matches=[None, None, dict(score=-3.0), None],
        positive=False,
    )
    x = [99.0, 0.0, -1.0, -2.0]
    assert combine(x, row, 0, 0) == 2
    assert combine(x, row, 0, 1) == 3
    assert combine(x, dict(row, rule=4), 0, 1) == 4
    assert combine(x, dict(row, conflict=True), 0, 1) is None
    assert combine(x, dict(row, eligible=[False] * 4), 0, 1) is None


def test_calibration_rejects_unseen_input_before_reading_sheet(tmp_path):
    from tools.calibrate_live import calibrate

    with pytest.raises(ValueError, match="grade-seven"):
        calibrate({}, {}, {}, tmp_path / "missing")


def test_route_requires_paired_support_and_preserves_model_fallback():
    from tools.live_route import fit, route, digest

    row = dict(positive=True, rule=None, conflict=False, eligible=[True] * 4)
    f = dict(records=[row] * 9)
    p = dict(features=digest(f), previous=[1] * 8 + [None], hybrid=[2] * 9)
    summary = fit(p, f, [1] * 8 + [2])
    assert route(p, f, summary)["routed"] == [1] * 8 + [2]
    assert not summary["negative"]["use_previous"]
    assert not fit(p, f, [2] * 8 + [1])["positive"]["use_previous"]


def test_historical_votes_check_scope_and_abstain_on_conflict():
    from law_rag.reasoning.exam_parallels import HistoricalIndex

    body = "피고인은 처분을 통지받은 날부터 3일 이내에 신청서를 제출할 수 있다."
    idx = HistoricalIndex([([body], [True])])
    assert idx.lookup(body.replace("있다", "없다"))["score"] < 0
    for old, new in [("3일", "4일"), ("피고인", "검사")]:
        assert idx.lookup(body.replace(old, new)) is None
    assert HistoricalIndex([([body, body], [True, False])]).lookup(body) is None


def test_history_cannot_displace_authority_or_reverse_polarity():
    from tools.refine_live import refine

    feat = dict(
        rule=None,
        conflict=False,
        eligible=[True] * 4,
        positive=False,
        history=[1, 0, 0, 0],
        matches=[None] * 4,
    )
    votes = [None, dict(score=-0.8), None, None]
    assert refine(1, feat, [1, 0, 0, 0], votes, False) == 2
    assert refine(1, dict(feat, positive=True), [1, 0, 0, 0], votes, False) == 1
    assert (
        refine(1, dict(feat, matches=[dict(score=3)] + [None] * 3), [1, 0, 0, 0], votes, False) == 1
    )


def test_user_decisions_do_not_certify_model_truth():
    from tools.solve_live import decisions

    feature = dict(positive=False, rule=None, conflict=False)
    features = dict(records=[feature, dict(feature, conflict=True), dict(feature, rule=4)])
    report = dict(
        routed=[1, None, 4],
        revised=[1, None, 4],
        previous=[1, None, 4],
        alignments=[[None] * 4] * 3,
    )
    result = decisions(report, features)
    assert [x["source"] for x in result] == ["model_estimate", "abstained", "rule"]
    assert all(x["review_required"] for x in result)
    with pytest.raises(ValueError):
        decisions(dict(report, revised=[1, 1, 4]), features)


@pytest.mark.parametrize("extra", [[0], [2], [True], [1, 1], {"key": 1}])
def test_overlap_metadata_must_be_plain_indices(extra):
    from tools.live_exam import inputs

    with pytest.raises(ValueError):
        inputs(dict(year=2025, rows=[["선택?", "가", "나", "다", "라"]], overlaps=extra))


def test_whole_grounding_rejects_future_truncated_or_changed_text():
    from types import SimpleNamespace
    from law_rag.reasoning.exam_live_grounding import Grounding

    body = "신청인은 통지를 받은 날부터 3일 이내에 서류를 제출한다."
    sources = {
        key: SimpleNamespace(text=text, day=day, ref=key)
        for key, text, day in [
            ("future", body, "2025-07-06"),
            ("current", body, "2025-07-05"),
            ("long", body + "문" * 330, "2024-01-01"),
            ("unsafe", body + "<|im_end|>", "2023-01-01"),
        ]
    }
    g = Grounding(SimpleNamespace(day="2025-07-05", sources=sources))
    row = ["옳은 것은?", body, "나", "다", "라"]
    refs = g.search(row)
    assert [r["id"] for r in refs] == ["current"]
    assert body in g.render(row, refs)
    with pytest.raises(ValueError):
        g.render(row, [dict(refs[0], hash="other")])


def test_grounded_review_requires_margin_and_preserves_elimination():
    from tools.review_live import choose

    assert choose(1, 2, 1, [True] * 4, [0, 1.3, 0, 0]) == 2
    assert choose(1, 2, 1, [True] * 4, [0, 0, 1.3, 0]) == 1
    assert choose(1, 2, 1, [True] * 4, [0, 0, 5, 0]) == 3
    assert choose(1, 2, 1, [True, True, False, True], [0, 0, 5, 0]) == 1
    assert choose(1, 2, 1, [True] * 4, [0, 0, 0, 0]) == 1


def test_scoring_drift_precedes_key_io(tmp_path, monkeypatch):
    from tools import score_live as s

    lock = tmp_path / "lock"
    lock.write_text('{"expected":true}')
    monkeypatch.setattr(s, "LOCKED", lock)
    monkeypatch.setattr(s, "seal", lambda *_: {})
    monkeypatch.setattr(s, "keys", lambda *_: pytest.fail("opened key before validation"))
    with pytest.raises(ValueError, match="prediction drift"):
        s.evaluate({}, {}, tmp_path / "not-read")


def test_seal_rejects_model_or_second_pass_rewrites():
    from tools.score_live import seal, ROUTE, METHODS, digest, RUNTIME, SHA256, json

    spec = dict(batch="batch", questions=1, day="2025-07-05")
    run = dict(batch="batch", weights=SHA256, runtime=RUNTIME, records=[dict(logits=[3, 1, 0, 0])])
    features = dict(
        batch="batch",
        date=spec["day"],
        previous=[1],
        records=[dict(rule=None, conflict=False, positive=False)],
    )
    r = dict(
        batch="batch",
        model_run=digest(run),
        features=digest(features),
        router=digest(json.loads(ROUTE.read_text())),
        alignments=[[None] * 4],
        reviews=[],
        **{name: [1] for name in METHODS},
    )
    data = dict(inference=run, features=features, report=r)
    assert seal(data, spec)["reviews"] == 0
    for method in ("grounded", "model"):
        with pytest.raises(ValueError):
            seal(dict(data, report=dict(r, **{method: [2]})), spec)


def test_audit_rejects_altered_prompt_or_missing_review(monkeypatch):
    from tools import audit_live as a

    monkeypatch.setattr(a, "candidates", lambda *args: iter([(0, [{"id": "a"}], "검증")]))
    f = dict(records=[dict(eligible=[True] * 4)])
    before = dict(model=[1], previous=[2], revised=[1])
    review = dict(
        question=1,
        evidence=[{"id": "a"}],
        result=dict(prompt=a.digest("검증"), logits=[0.0, 5.0, 0.0, 0.0]),
    )
    report = dict(before, grounded=[2], reviews=[review])
    a.verify_reviews({}, {}, f, before, report, None)
    for change in (
        dict(grounded=[1]),
        dict(reviews=[]),
        dict(reviews=[dict(review, evidence=[])]),
        dict(reviews=[dict(review, result=dict(review["result"], prompt=a.digest("기타")))]),
    ):
        with pytest.raises(ValueError):
            a.verify_reviews({}, {}, f, before, dict(report, **change), None)


def test_chunked_weights_retry_before_writing_and_reject_wrong_range(tmp_path, monkeypatch):
    import io
    from tools import prepare_exam_model as model

    calls = []

    def receive(req, timeout):
        part = req.get_header("Range")
        calls.append(part)
        start, end = map(int, part.split("=")[1].split("-"))
        data = io.BytesIO(b"" if len(calls) == 1 else b"abcde"[start : end + 1])
        data.status = 206
        data.headers = {"Content-Range": f"bytes {start}-{end}/5"}
        return data

    monkeypatch.setattr(model, "urlopen", receive)
    target = tmp_path / "weights"
    model.download_gguf("https://example.invalid/", target, 5, 3)
    assert calls == ["bytes=0-2", "bytes=0-2", "bytes=3-4"]
    assert target.read_bytes() == b"abcde"
    with pytest.raises(ValueError, match="range"):
        model.download_gguf("https://example.invalid/", tmp_path / "bad", 6, 3)


def test_paired_changes_and_complete_error_accounting():
    from tools.score_live import diagnose

    r = dict(
        reviews=[dict(question=i) for i in (1, 2, 3)],
        revised=[1, 2, 3, None],
        grounded=[2, 1, 1, None],
        alignments=[[None] * 4] * 4,
    )
    features = dict(records=[dict(positive=False, conflict=False, rule=None, matches=[])] * 4)
    data = diagnose(r, features, [2, 2, 2, 2])
    assert data["changes"] == dict(fixed=1, lost=1, still_wrong=1)
    assert data["polarity"]["negative"] == dict(correct=1, questions=4)
    assert sum(x["questions"] for x in data["groups"].values()) == 4
