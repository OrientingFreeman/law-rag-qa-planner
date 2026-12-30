"""Fit only on synthetic calibration pairs. Report every model, including ties and truncation."""

from collections import Counter
from math import isfinite, log
from .exam_judge_trials import TEST, FIT, align, pick, chat, digest, jobs
from .exam_live import RUNTIME, probabilities
from .exam_trial_models import included, MODELS
from .exam_variants import gemma_chat


def calibrated(logits, temperature):
    if temperature not in (1, 1.5, 2, 3, 4):
        raise ValueError("unregistered temperature")
    return probabilities([x / temperature for x in logits])


def quality(rows):
    n = len(rows)
    correct = sum(pick(ps) == answer for ps, answer in rows)
    nll = -sum(log(max(ps[answer], 1e-12)) for ps, answer in rows) / n
    brier = sum(sum((v - int(i == a)) ** 2 for i, v in enumerate(ps)) for ps, a in rows) / n
    return dict(n=n, correct=correct, nll=round(nll, 6), brier=round(brier, 6))


def fit(runs):
    candidates = []
    for mode in ("plain", "few"):
        for temp in (1, 1.5, 2, 3, 4):
            rows = [
                (calibrated(runs["fit", i, mode, 0]["logits"], temp), a)
                for i, (_, _, a) in enumerate(FIT)
            ]
            q = quality(rows)
            candidates.append((q["nll"], -q["correct"], temp, mode, q))
    _, _, temp, mode, q = min(candidates)
    return dict(mode=mode, temperature=temp, fit=q)


def validate(report):
    cfg = report["config"]
    name = cfg["name"]
    if cfg["weights"] != MODELS[name].SHA256 or cfg["runtime"] != RUNTIME or cfg["budget"] != 16:
        raise ValueError("unregistered model")
    expected = [(key, text) for key, text in jobs() if included(name, key)]
    runs = {}
    for item, (key, text) in zip(report["rows"], expected, strict=True):
        if name == "gemma3-4b":
            text = gemma_chat(text)
        raw = item["raw"]
        if (
            tuple(item["key"]) != key
            or item["pin"] != digest([cfg, key, text])
            or item["checksum"] != digest(raw)
            or not 0 < raw["tokens"] < 3072
            or not isfinite(item["seconds"])
            or item["seconds"] < 0
        ):
            raise ValueError("trial binding changed")
        if key[2] == "natural":
            if raw["choice"] not in (0, 1, 2, 3, None) or not 0 <= raw["generated"] <= 8:
                raise ValueError("invalid verbal verdict")
        else:
            probabilities(raw["logits"])
            if key[2] == "think":
                if (
                    raw["stop"] not in ("limit", "closed", "eos")
                    or not 0 <= raw["generated"] <= cfg["budget"]
                ):
                    raise ValueError("invalid budget")
            elif raw["prompt"] != digest(text):
                raise ValueError("different prompt")
        runs[key] = raw
    return runs


def diagnostics(runs):
    counts = {}
    positions = Counter()
    stable = 0
    for mode in ("plain", "long", "think", "natural", "rotations"):
        results = Counter()
        for i, (_, _, gold) in enumerate(TEST[:4]):
            guesses = []
            for t in range(4 if mode == "rotations" else 1):
                x = runs["test", i, "plain" if mode == "rotations" else mode, t]
                if mode == "natural":
                    pred = x["choice"]
                else:
                    pred = pick(align(x["logits"], t))
                guesses.append(pred)
                if mode == "rotations":
                    positions["tie" if pred is None else "ABCD"[(pred - t) % 4]] += 1
                if mode == "think":
                    results[x["stop"]] += 1
                results["n"] += 1
                results["correct"] += pred == gold
                results["conditional"] += pred == 2
                results["no_verdict"] += pred is None
            if mode == "rotations":
                stable += len(set(guesses)) == 1 and guesses[0] is not None
        counts[mode] = results
    return dict(results=counts, positions=positions, stable=stable)


def summary(report):
    runs = validate(report)
    choice = fit(runs)
    tests = {}
    for tag, mode, t in (
        ("plain", "plain", 1),
        ("few", "few", 1),
        ("selected", choice["mode"], choice["temperature"]),
    ):
        tests[tag] = quality(
            [
                (calibrated(runs["test", i, mode, 0]["logits"], t), a)
                for i, (_, _, a) in enumerate(TEST)
            ]
        )
    paired = [item for item in report["rows"] if included("2b", item["key"])]
    return dict(
        config=report["config"],
        run=digest(report),
        selection=choice,
        test=tests,
        diagnostic=diagnostics(runs) if report["config"]["name"] == "9b" else None,
        requests=len(runs),
        load_seconds=report["load_seconds"],
        peak_kib=report["peak_kib"],
        common_tokens=sum(x["raw"]["tokens"] for x in paired),
        common_seconds=round(sum(x["seconds"] for x in paired), 3),
    )
