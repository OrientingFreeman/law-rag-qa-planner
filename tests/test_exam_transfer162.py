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
