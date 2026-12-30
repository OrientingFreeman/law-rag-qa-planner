import pytest
from law_rag.reasoning.exam_judge_trials import TEST, FIT, DEMOS, align, pick, chat, digest, jobs
from law_rag.reasoning.exam_trial_metrics import fit, diagnostics, calibrated, summary
from law_rag.reasoning.exam_trial_models import included, MODELS
from law_rag.reasoning.exam_live import RUNTIME


def test_balance_and_isolation():
    assert len({p for p, c, i in (*FIT, *TEST, *DEMOS)}) == 24
    assert len(list(jobs())) == 56
    assert len([k for k, t in jobs() if included("2b", k)]) == 32
    for t in range(4):
        logits = [int((j + t) % 4 == 2) * 8 for j in range(4)]
        assert pick(align(logits, t)) == 2
    with pytest.raises(ValueError):
        chat("<|im_start|>", "x")
    with pytest.raises(ValueError):
        calibrated([1] * 4, 0)


def test_calibration_uses_fit_only_and_does_not_break_ties():
    runs = {
        ("fit", i, mode, 0): dict(logits=[float(j == a and mode == "few") for j in range(4)])
        for mode in ("plain", "few")
        for i, (_, _, a) in enumerate(FIT)
    }
    assert fit(runs)["mode"] == "few"
    assert pick([0.25] * 4) is None


def test_constant_token_bias_and_tamper():
    cfg = dict(name="9b", weights=MODELS["9b"].SHA256, runtime=RUNTIME, threads=8, budget=16)
    rows = []
    for key, text in jobs():
        raw = dict(prompt=digest(text), tokens=40, logits=[0, 0, 8, 0])
        if key[2] == "think":
            raw.update(generated=16, stop="limit")
        if key[2] == "natural":
            raw = dict(tokens=20, generated=2, choice=None)
        rows.append(
            dict(raw=raw, key=key, seconds=1, checksum=digest(raw), pin=digest([cfg, key, text]))
        )
    report = dict(rows=rows, config=cfg, load_seconds=1, peak_kib=1)
    d = summary(report)["diagnostic"]
    assert d["stable"] == 0 and d["positions"]["C"] == 16
    assert d["results"]["natural"]["no_verdict"] == 4
    rows[-1]["raw"]["logits"][1] = 100
    with pytest.raises(ValueError):
        summary(report)


def test_stages_bind_whole_source_and_require_matching_scope():
    from law_rag.reasoning.exam_staged_review import select, review, measure

    text = "검사는 자료를 제출할 수 있다."
    h = dict(
        complete=True,
        mismatch=[],
        tier="new",
        score=0.5,
        id="unit",
        kind="law",
        excerpt=digest(text),
        contrary=False,
    )

    def chosen(hit):
        return select(dict(votes=[dict(hit=hit)]))

    assert chosen(h) == h
    for change in (dict(tier="discovery"), dict(complete=False), dict(mismatch=["actors"])):
        assert chosen(dict(h, **change)) is None
    assert review(text, text, h, "2020-01-01")["comparison"]["result"] is True
    with pytest.raises(ValueError):
        review(text, text + "X", h, "2020-01-01")
    raw = dict(logits=[1, 2, 3, 4], tokens=50, prompt=digest("p"))
    assert measure(raw, "p", dict(temperature=1))["outcome"] == "insufficient"


from law_rag.reasoning.exam_scoped_semantics import relation


@pytest.mark.parametrize(
    "a,b,expected",
    [
        ("법원은 서류를 교부해야 한다.", "법원이 서류를 교부할 의무가 있다.", True),
        ("검사는 자료를 보관할 수 있다.", "검사는 자료를 보관할 수 없는 것은 아니다.", True),
        ("검사는 서류를 제출했다.", "서류가 검사에 의하여 제출되었다.", True),
        ("이 행위는 금지행위에 해당한다.", "이 행위는 금지행위에 해당하지 않는 것은 아니다.", True),
        ("이 조서의 사용이 허용된다.", "이 조서의 사용이 허용되지 않는다.", False),
        ("이 조서의 사용이 허용된다.", "다른 조서의 사용이 허용되지 않는다.", None),
        ("모든 조서가 공개된다.", "모든 조서가 공개되지 않는다.", None),
        ("동의는 공개의 필요조건이다.", "동의가 있으면 공개가 있다.", None),
        ("동의는 공개의 필요조건이다.", "공개가 있으면 동의가 있다.", True),
        (
            "법원은 신청이 있는 경우에는 기록을 교부할 수 있다.",
            "법원은 기록을 교부할 수 있다.",
            None,
        ),
        ("검사는 자료를 제출할 수 있다.", "검사는 자료를 제출해야 한다.", None),
        (
            "검사는 자료를 제출할 수 있다. 그리고 법원은 기록을 보관할 수 있다.",
            "검사는 자료를 제출할 수 있다. 그리고 법원은 기록을 보관할 수 없다.",
            False,
        ),
    ],
)
def test_scoped_semantics(a, b, expected):
    assert relation(a, b) is expected


from law_rag.reasoning.exam_history import History
from law_rag.reasoning.exam_effect_graph import EffectGraph
from law_rag.reasoning.exam_authorities import Unit
from types import SimpleNamespace


def graph(*texts):
    units = [
        Unit(f"cpa.{n}.1", str(n), "법리", text, "l1", "2020-01-01", "new")
        for n, text in enumerate(texts)
    ]
    return EffectGraph(units, SimpleNamespace(provenance=lambda p: p["ids"]))


def test_chain_requires_a_case_witness_and_direction():
    g = graph(
        "신청이 있는 경우에는 대리권한이 있다.",
        "대리권한이 있는 경우에는 검사는 서류를 제출할 수 있다.",
    )
    claim = "검사는 서류를 제출할 수 있다."
    paths = list(g.prove(claim, History("신청이 있다.")))
    assert len(paths) == 1 and paths[0]["truth"] and len(paths[0]["ids"]) == 2
    assert len(paths[0]["facts"]) == 1
    for text in ("", "신청이 없다.", "신청이 있다. 신청이 없다.", "신청이 있다는 주장이다."):
        assert not list(g.prove(claim, History(text)))
    assert not list(g.prove("신청이 있다.", History(claim)))


def test_cycles_opposed_conclusions_and_exceptions():
    g = graph(
        "신청권한이 있는 경우에는 대리권한이 있다.", "대리권한이 있는 경우에는 신청권한이 있다."
    )
    assert not g.resolve("신청권한이있다", History(""))
    g = graph("신청이 있는 경우에는 대리권한이 있다.", "신청이 있는 경우에는 대리권한이 없다.")
    assert not g.resolve("대리권한이있다", History("신청이 있다."))
    g = graph("법원은 결과를 통지해야 한다. 다만, 동의가 있는 경우에는 그러하지 아니하다.")
    claim = "법원은 결과를 통지해야 한다."
    assert not list(g.prove(claim, History("")))
    assert [p["truth"] for p in g.prove(claim, History("동의가 있다."))] == [False]


def test_allegations_are_observations_not_a_verdict():
    from law_rag.reasoning.exam_case_transfer import allegations, observations

    a = allegations(
        "‘甲이 2020. 5. 2. 乙에게 교부하였다’라고 기소하였다가 ‘甲이 2020. 5. 3. 丙에게 대여하였다’로 변경하였다."
    )
    assert a["review"] and "truth" not in a and "actors" not in a["changed"]
    assert set(a["changed"]) == {"people", "dates", "counterparts", "actions"}
    assert observations("2021. 2. 29. 제출")["invalid_date"]
    assert not allegations("‘甲이 제출했다’라고 진술하였다.")


def test_missing_statute_and_ambiguous_role_block_paths():
    from law_rag.reasoning.exam_case_transfer import extend

    g = graph("법원은 자료를 제출해야 한다.")
    g.asof.provenance = lambda p: None
    with pytest.raises(ValueError):
        list(g.prove("법원은 자료를 제출해야 한다.", History("")))
    assert not History("甲은 피고인이다. 甲은 피의자가 되었다.").bind(
        "甲은 현재 기록을 열람할 수 있다."
    )
    c = dict(state="TRUE", proofs=[dict(truth=True)])
    assert extend([c], [[dict(truth=False)]])[0]["state"] == "CONFLICT" and c["state"] == "TRUE"


def test_new_reading_replaces_rather_than_repeats():
    from tools.run_transfer162 import votes

    old = dict(hit=dict(id="a"), name="before")
    new = dict(hit=dict(id="a"), name="new")
    row = dict(search=dict(claim="key"), votes=[old])
    assert votes([row], {"key": new})[0]["votes"] == [new]
    assert row["votes"] == [old]
    with pytest.raises(ValueError):
        votes([row], {"key": dict(hit=dict(id="bad"))})


def test_both_locks_must_pass_before_keys_are_opened(monkeypatch, tmp_path):
    from tools import score_transfer162 as score

    monkeypatch.setattr(score, "read", lambda p: {})
    monkeypatch.setattr(score.prior, "paper", lambda d, y: ({"year": y}, "day"))
    visited = []

    def check(b, *args):
        visited.append(b["year"])
        if len(visited) == 2:
            raise ValueError("second lock")

    monkeypatch.setattr(score, "verify", check)
    with pytest.raises(ValueError, match="second lock"):
        score.grade(tmp_path, tmp_path, tmp_path, tmp_path)
    assert visited == [2019, 2020]


def test_published_transfer_controls():
    from tools.run_transfer162 import ARMS, DATA, read

    comparison = read(DATA / "exam_transfer162_models.json")
    stress = read(DATA / "exam_transfer162_probe.json")
    assert stress["prior"] == read(DATA / "exam_readiness_probe.json")["variants"]
    assert set(comparison["models"]) == set(MODELS)
    for k, r in comparison["models"].items():
        assert r["config"]["weights"] == MODELS[k].SHA256
        assert r["test"]["selected"]["n"] == comparison["test_pairs"]
    for year in (2019, 2020):
        old = read(DATA / f"exam_readiness_lock_{year}.json")
        lock = read(DATA / f"exam_transfer162_lock_{year}.json")
        result = read(DATA / f"exam_transfer162_metrics_{year}.json")
        assert result["year"] == lock["year"] == year and result["role"] == "development_regression"
        assert result["lock"] == digest(lock)
        assert (
            lock["stress"] == digest(stress) and lock["trials"] == comparison["models"]["9b"]["run"]
        )
        assert old["result"] == lock["baseline"]
        assert old["predictions"]["integrated"] == lock["predictions"]["stage154"]
        assert old["predictions"]["generic"] == lock["predictions"]["generic154"]
        assert set(lock["predictions"]) == set(ARMS)
        for k in ("all", "distinct"):
            scores = result[k]["scores"]
            assert set(scores) == set(ARMS)
            for change, counts in result[k]["changes"].items():
                a, b = change.split("_to_")
                assert (
                    scores[a]["correct"] + len(counts["fixed"]) - len(counts["lost"])
                    == scores[b]["correct"]
                )


def test_bound_participant_and_chain_link_to_exact_facts():
    from law_rag.reasoning.exam_case_transfer import apply
    from law_rag.reasoning.exam_composite import Split
    from types import SimpleNamespace

    t = "甲은 현재 기록을 제출할 수 있다."
    row = ["甲은 피고인이다. 옳은 것은?", t]
    layout = Split("single", ("A",), (t,), ((True,),))
    u = Unit("cpa.1.1", "1", "제출", "피고인은 기록을 제출할 수 있다.", "l", "2020-01-01", "new")
    search = SimpleNamespace(
        index=SimpleNamespace(
            units={u.key: u}, asof=SimpleNamespace(provenance=lambda p: p["ids"])
        ),
        resolve=lambda h: u.text,
    )
    hit = dict(id=u.key, complete=True, tier="new")
    j = dict(search=dict(claim=digest([row[0], "A", t]), ranking=[hit], selected={}))
    paths, trace = apply(row, layout, [dict(label="A")], [j], search)
    assert trace["claims"][0]["role"]
    assert paths[0][0]["method"] == "bound_role" and paths[0][0]["facts"]
