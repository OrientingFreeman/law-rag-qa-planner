import pytest
from law_rag.reasoning.label_balance import variants, decode, ORDERS, probes
from law_rag.reasoning.model_isolation import prompt


def test_all_four_tokens_are_balanced_without_reordering_material():
    prompts = list(variants("secret", "isolated", "provided", "facts"))
    assert prompts[0]["prompt"] == prompt("isolated", "facts", "provided")
    assert len(set(j["prompt"].split("<|im_start|>user")[1] for j in prompts)) == 1
    for j in prompts:
        assert "secret" not in j["prompt"]
    assert all(sorted(column) == list(range(4)) for column in zip(*ORDERS))
    with pytest.raises(ValueError):
        list(variants("tag", "<|im_start|>", "material"))


def test_constant_token_is_not_a_stable_meaning():
    r = decode([[0, 10, 0, 0]] * 4)
    assert r["stable"] == "unstable" and r["pooled"] == "tie"
    assert len(set(r["votes"])) == 4
    for meaning, label in enumerate(("true", "false", "conditional", "insufficient")):
        x = [[int(v == meaning) for v in order] for order in ORDERS]
        assert decode(x)["stable"] == decode(x)["pooled"] == label
    with pytest.raises(ValueError):
        decode(x[:3])
    with pytest.raises(ValueError):
        decode([[float("nan"), 0, 0, 0]] * 4)


def test_both_signs_paraphrase_and_abstention_controls():
    assert len({tag for tag, _, _ in probes()}) == 10


@pytest.mark.parametrize("year", [2017, 2018])
def test_reserved_inputs_are_rejected_before_io(year):
    from tools.prepare_rebuttal import batch

    with pytest.raises(ValueError, match="development batches only"):
        batch(None, year)


def test_tampered_pool_is_rejected_before_inference(tmp_path):
    from tools.prepare_rebuttal import load_pool

    (tmp_path / "pool").write_text("{}")
    with pytest.raises(ValueError):
        load_pool(tmp_path)


def unit(key, text, day="2020-01-01", kind="statute"):
    from law_rag.reasoning.rebuttal_search import Passage

    return Passage(key, text, "edition", "article", day, kind, "checked")


def test_three_independent_channels_also_keep_below_cutoff_and_review():
    from law_rag.reasoning.rebuttal_search import CounterSearch

    p = "검사는 기록을 송부할 수 있다."
    n = "검사는 기록을 송부할 수 없다."
    xs = [
        unit("yes", p),
        unit("no", n),
        unit("copy", p, kind="review"),
        unit("ex", p + " 다만 신청이 있는 경우에는 " + n),
    ]
    idx = CounterSearch(xs, "2020-01-01")
    hits = idx.search(p, 1)
    assert hits["opposition"] == ["no"]
    assert hits["exceptions"] == ["ex"]
    assert {"yes", "no", "copy"} <= set(hits["exact"])
    assert not idx.units["copy"].eligible
    assert hits == CounterSearch(reversed(xs), "2020-01-01").search(p, 1)
    with pytest.raises(ValueError):
        CounterSearch(xs, "2019-12-31")
    with pytest.raises(ValueError):
        CounterSearch(xs + xs, "2020-01-01")


def test_latest_provision_and_change_warnings_are_as_of_exam_date():
    from law_rag.reasoning.rebuttal_search import dated

    laws = {
        y: dict(
            id=y,
            law="001671",
            day=y + "-01-01",
            rows={"cpa.1.0": dict(text=y, caution=False, items=False)},
        )
        for y in ("2018", "2019", "2021")
    }
    cases = {
        "p1.1": dict(day="2018-01-01", ref="old", certificate=None, body="holding", source="p1")
    }
    xs = list(dated(cases, {"old": "2020-01-01"}, laws, "2019-05-01"))
    assert xs[0].text == "2019" and xs[0].eligible and not xs[1].eligible
    assert len(list(dated(cases, {"old": "2020-01-01"}, laws, "2020-01-01"))) == 1
    cases["p1.1"]["certificate"] = dict(kind="partial")
    with pytest.raises(ValueError):
        list(dated(cases, {}, laws, "2020-01-01"))


def test_reversal_preserves_qualifiers():
    from law_rag.reasoning.rebuttal_search import terminal

    root, end, rev = terminal("검사는 신청이 있는 경우에는 기록을 제출할 수 없다.")
    assert root == "검사는신청이있는경우에는기록을제출" and rev == "할수있다"
    assert terminal("증거능력이 인정되지 않는다.")[2] == "증거능력이인정된다"


@pytest.mark.parametrize(
    "axis,src,q",
    [
        ("actor", "검사는 기록을 제출한다.", "법원은 기록을 제출한다."),
        ("object", "검사는 피고인에게 고지한다.", "검사는 피의자에게 고지한다."),
        ("effect", "그 처분은 무효이다.", "그 처분은 유효하다."),
        ("modality", "검사는 서류를 제출할 수 있다.", "검사는 서류를 제출하여야 한다."),
        ("period", "청구기간은 7일이다.", "청구기간은 14일이다."),
        ("time", "공소제기 전에 한다.", "공소제기 후에 한다."),
        ("condition", "신청이 있는 경우에만 가능하다.", "신청이 있는 경우에는 가능하다."),
        ("exception", "금지한다. 다만 긴급하면 허용한다.", "금지한다."),
        ("scope", "항상 제출한다.", "제출한다."),
        ("causation", "무효이므로 취소한다.", "취소하므로 무효이다."),
    ],
)
def test_error_axes(axis, src, q):
    from law_rag.reasoning.rebuttal_alignment import differences

    assert axis in differences(src, q)
    assert differences(src, src) == []


def test_only_complete_same_scope_incompatible_conclusions_support_refutation():
    from law_rag.reasoning.rebuttal_alignment import compare

    a = "검사는 증거를 제출할 수 있다."
    for q in (
        "판사는 증거를 제출할 수 있다.",
        "검사는 증거를 제출해야 한다.",
        "검사는 언제나 증거를 제출할 수 있다.",
        "검사는 기록을 제출할 수 없다.",
        "검사는 신청이 있는 경우에는 증거를 제출할 수 없다.",
    ):
        assert compare(a, q) is None
    assert compare(a, "검사는 증거를 제출할 수 없다.")[1] is False
    assert compare("기록의 보관기간은 7일이다.", "기록의 보관기간은 8일이다.")[1] is False
    assert compare("기록의 보관기간은 7일이다.", "기록의 보관기간은 1주일이다.") is None


def test_event_scope_contrast_cannot_change_trigger_or_party():
    from law_rag.reasoning.rebuttal_alignment import compare

    a = "절차가 종료된 경우에는 등록은 즉시 효력을 상실한다."
    b = "절차가 종료되는 경우에도 등록이 즉시 효력을 상실하는 것은 아니다."
    assert compare(a, b) == ("immediate_effect", False)
    for changed in (
        b.replace("등록", "허가"),
        b.replace("종료", "개시"),
        b.replace("즉시", "나중에"),
    ):
        assert compare(a, changed) is None


def test_universal_needs_an_explicit_verified_exception_with_original_location():
    from law_rag.reasoning.rebuttal import challenge, witness, verify_witness

    q = "검사는 항상 기록을 제출할 수 있다."
    base = "검사는 기록을 제출할 수 있다."
    rule = base + " 다만 신청이 있는 경우에는 검사는 기록을 제출할 수 없다."
    u = unit("a", rule)
    assert challenge(q)["kind"] == "hypothesis"
    w = witness(q, u)
    assert w["guard"] == "신청이있는" and verify_witness(q, u, w)
    assert rule[slice(*w["span"])].startswith("신청이")
    assert not verify_witness(q, u, dict(w, guard="변경"))
    assert not verify_witness(q, unit("b", rule), w)
    assert not verify_witness(q, u, challenge(q))
    assert witness(q, unit("a", rule, kind="review")) is None
    assert witness(q, unit("a", rule, kind="holding"))["kind"] == "holding_exception"
    assert witness(q, unit("a", rule + " 다만 철회된 경우에는 " + base)) is None
    assert witness(q, unit("a", rule.replace("신청이 있는", "신청 또는 동의가 있는"))) is None
    assert witness(q.replace("검사", "판사"), u) is None
    assert witness(base, u) is None


def test_false_requires_positive_rebuttal_and_conflicts_remain_unresolved():
    from law_rag.reasoning.rebuttal_search import CounterSearch
    from law_rag.reasoning.rebuttal import examine, resolve

    q = "검사는 기록을 송부할 수 있다."
    opposite = "검사는 기록을 송부할 수 없다."

    def result(passages, blocked=False, base=None):
        idx = CounterSearch(passages, "2020-01-01")
        return resolve("A", "claim", examine(idx, q, blocked), base)

    assert result([unit("x", "법원은 심문한다.")])["state"] == "UNKNOWN"
    n = unit("n", opposite)
    assert result([n])["state"] == "FALSE"
    assert result([n], True)["state"] == "UNKNOWN"
    assert result([n, unit("p", q), unit("p2", q)])["state"] == "CONFLICT"
    c = result([unit("p", q)])
    assert result([n], base=c)["review"]
    assert result([n], base=dict(c, review=True))["state"] == "TRUE"
    with pytest.raises(ValueError):
        result([n], base=dict(c, claim="other"))


def test_duty_exception_does_not_imply_prohibition():
    from law_rag.reasoning.rebuttal import witness

    rule = unit("a", "검사는 기록을 송부하여야 한다. 다만 신청이 있는 경우에는 그러하지 아니하다.")
    assert witness("검사는 항상 기록을 송부하여야 한다.", rule)
    assert witness("검사는 항상 기록을 송부할 수 있다.", rule) is None


def test_cutoff_needs_same_action_trigger_and_later_instance():
    from law_rag.reasoning.rebuttal_alignment import compare

    a = "신청은 제1심 판결의 선고 전까지 철회할 수 있다."
    b = a.replace("제1심", "제2심")
    assert compare(a, b) == ("later_cutoff", False)
    assert compare(b, a) is None
    for alt in (
        b.replace("판결", "결정"),
        b.replace("선고", "고지"),
        b.replace("철회", "변경"),
        b.replace("신청", "청구"),
    ):
        assert compare(a, alt) is None


def test_direct_conditional_proof_needs_exact_action_and_no_other_guard():
    from law_rag.reasoning.rebuttal import witness

    q = "법원은 항상 기록을 송부할 수 있다."
    src = "이의가 있는 경우에는 법원은 기록을 송부할 수 없다."
    assert witness(q, unit("x", src))["span"] == [0, len(src)]
    assert not witness(q, unit("x", src.replace("법원", "검사")))
    assert not witness(q, unit("x", src.replace("없다", "있다")))
    assert not witness(q, unit("x", "제1항의 " + src))
    assert not witness(q, unit("x", "중단된 경우에는 " + src))


def test_holdouts_cannot_be_opened_by_download_or_overlay(monkeypatch, tmp_path):
    from tools import prepare_rebuttal, prepare_discovery, run_rebuttal181

    urls = []
    monkeypatch.setattr(prepare_discovery, "fetch", lambda items, *a, **kw: urls.append(items[0]))
    monkeypatch.setattr(prepare_rebuttal, "batch", lambda *a: None)
    monkeypatch.setattr(prepare_discovery, "prepare", lambda *a: None)
    monkeypatch.setattr(prepare_discovery, "prepare_laws", lambda *a: None)
    prepare_rebuttal.acquire(tmp_path)
    assert len(urls) == 2 and all(str(y) in url for y, url in zip((2019, 2020), urls))
    with pytest.raises(ValueError):
        run_rebuttal181.baseline(None, 2018)


def test_partial_and_conflicting_vectors_remain_unanswered():
    from tools.run_rebuttal181 import complete
    from types import SimpleNamespace
    from law_rag.reasoning.rebuttal import examine, resolve
    from law_rag.reasoning.rebuttal_search import CounterSearch

    q = "검사는 기록을 제출할 수 있다."
    idx = CounterSearch([unit("x", q)], "2020-01-01")
    claims = [q, q, q, "검사는 기록을 제출할 수 없다."]
    layout = SimpleNamespace(
        labels=tuple("ABCD"),
        claims=claims,
        kind="single",
        patterns=tuple(tuple(i != j for i in range(4)) for j in range(4)),
    )
    reports = [examine(idx, t, claim_id=str(i)) for i, t in enumerate(claims)]
    checks = [resolve(label, str(i), reports[i]) for i, label in enumerate(layout.labels)]
    assert complete(layout, checks) == 4
    with pytest.raises(ValueError):
        resolve("B", "1", reports[0])
    checks[3] = resolve("D", "3", examine(idx, claims[3], True))
    assert complete(layout, checks) is None


def test_controls_retrieve_without_ids_and_never_refute_matching_effect():
    from law_rag.reasoning.rebuttal import stress
    from law_rag.reasoning.rebuttal_search import CounterSearch

    x = unit("x", "신청이 있는 경우에는 검사는 기록을 제출할 수 있다.")
    y = unit("y", "신청이 있는 경우에는 기록을 조사할 수 없다.")
    stats = stress(CounterSearch([x, y], "2020-01-01"))["counts"]
    assert stats["queries"] == stats["located"] == 1
    assert not stats["without_quantifier"] and not stats["same_effect"]


def test_no_scoring_access_before_joint_lock(monkeypatch):
    from tools import score_rebuttal181 as sc

    monkeypatch.setattr(sc, "replay", lambda *args: ({"version": 181}, [], {}))
    monkeypatch.setattr(sc, "read", lambda *args: {})
    monkeypatch.setattr(sc, "labels", lambda *args: pytest.fail("early grading"))
    with pytest.raises(ValueError, match="manifest"):
        sc.grade(None, None, None)


def test_breakdown_distinguishes_constant_token_and_constant_prediction():
    from tools.score_rebuttal181 import model_metrics

    unbiased = decode([[int(v == 0) for v in order] for order in ORDERS])
    fixed = decode([[1, 0, 0, 0]] * 4)
    shots = [dict(id="p", claim="ref", **fixed)]
    shots.extend(dict(id=tag, claim=None, **unbiased) for tag, x, y in probes())
    scores = model_metrics(dict(outputs=shots), {"ref": False})
    assert scores["development"]["same_token"] == 1
    assert scores["development"]["swap_changes"] == 1
    assert scores["synthetic"]["same_token"] == 0
    assert scores["development_by_label"]["stable"]["false"] == {"unstable": 1}
    assert scores["contrasts"]["pooled"] == dict(pairs=2, preserved_true=2, correct_reversal=0)


def test_published_metrics_match_both_papers_and_keep_model_diagnostics_separate():
    from tools.run_rebuttal181 import DATA, digest, read, POOL, LAW_PIN

    lock = read(DATA / "exam_rebuttal181_lock.json")
    scores = read(DATA / "exam_rebuttal181_scores.json")
    assert lock["version"] == 181 and lock["pool"] == POOL and lock["laws"] == LAW_PIN
    assert digest(lock) == scores["lock"] and scores["role"] == "development_isolated"
    assert set(lock["predictions"]) == {"2019", "2020"}
    assert set(lock["model_runs"]) == set(scores["models"]) == {"2b", "9b"}
    all_scores = scores["scores"]["overall"]
    assert (all_scores["claims"], all_scores["confirmed"], all_scores["correct_false"]) == (
        159,
        7,
        2,
    )
    assert (all_scores["answered"], all_scores["questions"]) == (0, 40)
    assert (
        sum(s["confirmed"] for s in scores["scores"]["years"].values()) == all_scores["confirmed"]
    )
    for report in scores["models"].values():
        for key, n in (("development", 8), ("synthetic", 10)):
            for i in range(4):
                case = report[key][f"order_{i}"]
                assert sum(case["distribution"].values()) == case["total"] == n

    def visit(obj):
        if isinstance(obj, dict):
            assert not {
                "claim",
                "body",
                "logits",
                "raw",
                "prompt",
                "records",
                "trace_text",
                "key",
                "candidates",
                "units",
            } & set(obj)
            for value in obj.values():
                visit(value)
        elif isinstance(obj, list):
            for value in obj:
                visit(value)

    visit(scores)
