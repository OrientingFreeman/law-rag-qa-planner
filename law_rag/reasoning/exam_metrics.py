"""Paired whole-paper evaluation. Cost means marginal API spend, excluding local hardware."""

from collections import Counter
from math import ceil, isfinite
from .exam_evaluation import digest
from .exam_variants import MODELS
from .exam_live import RUNTIME

MODES = ("direct", "rag")


def valid_number(x):
    return type(x) in (int, float) and isfinite(x) and x >= 0


def check_run(run, batch_id, day, items):
    if (
        run["batch"] != batch_id
        or run["date"] != day
        or run["plan"] != digest(items)
        or not items
        or len(run["records"]) != len(items)
    ):
        raise ValueError("unequal comparison cohort or retrieval plan")
    config = run["config"]
    provider = config["provider"]
    if provider == "local":
        v = MODELS.get(config["model"])
        if v is None or config["weights"] != v.SHA256 or config["runtime"] != RUNTIME:
            raise ValueError("unregistered weights")
    elif provider not in ("openai", "gemini"):
        raise ValueError("unknown provider")
    for pair, (plain, rag, refs) in zip(run["records"], items, strict=True):
        if pair["evidence"] != refs or (not refs and pair["direct"] != pair["rag"]):
            raise ValueError("evidence or reuse mismatch")
        for mode, text in zip(MODES, (plain, rag), strict=True):
            entry = pair[mode]
            if entry["prompt"] != digest(text):
                raise ValueError("prompt drift")
            value = entry["choice"]
            if (value is not None and (type(value) != int or value not in range(1, 5))) or (
                (entry["status"] == "ok") != (value is not None)
            ):
                raise ValueError("invalid response")
            if type(entry["elapsed_ns"]) != int or entry["elapsed_ns"] < 0:
                raise ValueError("invalid timing")
            for k in ("input_tokens", "output_tokens"):
                if entry[k] is not None and (type(entry[k]) != int or entry[k] < 0):
                    raise ValueError("invalid token usage")


def price(entry, config, rates):
    if config["provider"] == "local":
        return 0.0
    key = config["provider"] + "/" + config["model"]
    if key not in rates or entry["input_tokens"] is None or entry["output_tokens"] is None:
        return None
    pair = rates[key]
    if not isinstance(pair, list) or len(pair) != 2 or not all(valid_number(x) for x in pair):
        raise ValueError("rates require non-negative input and output USD per million tokens")
    return (entry["input_tokens"] * pair[0] + entry["output_tokens"] * pair[1]) / 1e6


def costs(entries, config, rates):
    values = [price(e, config, rates) for e in entries]
    return None if None in values else sum(values)


def summarize(entries, sheet, config, rates):
    n = len(entries)
    if not n or any(type(k) != int or not 1 <= k <= 4 for k in sheet):
        raise ValueError("invalid sheet")
    correct = sum(e["choice"] == k for e, k in zip(entries, sheet, strict=True))
    times = sorted(e["elapsed_ns"] / 1e6 for e in entries)
    spend = costs(entries, config, rates)
    stops = Counter(e["stop"] for e in entries if "stop" in e)
    return dict(
        questions=n,
        answered=sum(e["choice"] is not None for e in entries),
        correct=correct,
        percent=round(correct * 100 / n, 2),
        status=dict(Counter(e["status"] for e in entries)),
        mean_ms=sum(times) / n,
        p95_ms=times[ceil(0.95 * n) - 1],
        thinking=dict(stops),
        api_usd=spend,
        usd_per_question=spend / n if spend is not None else None,
    )


def summary(run, sheet, rates, omit=None):
    rows = run["records"]
    if len(sheet) != len(rows):
        raise ValueError("incorrect number of questions")
    indices = [i for i in range(len(sheet)) if i != omit]
    keys = [sheet[i] for i in indices]
    config = run["config"]
    result = {k: summarize([rows[i][k] for i in indices], keys, config, rates) for k in MODES}
    matched = [i for i in indices if rows[i]["evidence"]]
    actual = [rows[i]["direct"] for i in indices] + [rows[i]["rag"] for i in matched]
    fixed = lost = 0
    for i in matched:
        before, after = (rows[i][k]["choice"] == sheet[i] for k in MODES)
        fixed += after and not before
        lost += before and not after
    return dict(
        config=config,
        **result,
        paired=dict(retrieved=len(matched), fixed=fixed, lost=lost),
        unique_inputs=len(actual),
        experiment_api_usd=costs(actual, config, rates),
    )
