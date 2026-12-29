"""Choose one measured strategy under deployment limits without scoring the new paper."""

from dataclasses import dataclass, asdict
from collections import Counter
from .exam_metrics import MODES, summary, valid_number, digest


@dataclass(frozen=True)
class Limits:
    max_usd: float | None = None
    max_p95_ms: float | None = None
    tolerance_points: float = 0
    min_coverage: float = 1

    def __post_init__(self):
        if any(v is not None and not valid_number(v) for v in (self.max_usd, self.max_p95_ms)):
            raise ValueError("budgets must be finite and non-negative")
        if not valid_number(self.tolerance_points) or self.tolerance_points > 100:
            raise ValueError("invalid accuracy tolerance")
        if not valid_number(self.min_coverage) or not 0 < self.min_coverage <= 1:
            raise ValueError("invalid coverage threshold")


def select(results, limits, available=None):
    options = []
    for i, row in enumerate(results):
        config = row["config"]
        if available is not None and not available(config):
            continue
        for mode in MODES:
            m = row[mode]
            price = m["usd_per_question"]
            latency = m["p95_ms"]
            if not valid_number(price) or not valid_number(latency):
                continue
            if limits.max_usd is not None and price > limits.max_usd:
                continue
            if limits.max_p95_ms is not None and latency > limits.max_p95_ms:
                continue
            if not 0 <= m["correct"] <= m["answered"] <= m["questions"] or not m["questions"]:
                raise ValueError("bad calibration counts")
            if m["answered"] / m["questions"] < limits.min_coverage:
                continue
            options.append(
                dict(
                    index=i,
                    mode=mode,
                    config=config,
                    percent=100 * m["correct"] / m["questions"],
                    usd=price,
                    p95_ms=latency,
                )
            )
    if not options:
        return None
    floor = max(x["percent"] for x in options) - limits.tolerance_points
    return min(
        (x for x in options if x["percent"] >= floor),
        key=lambda x: (x["usd"], x["p95_ms"], -x["percent"], digest(x["config"]), x["mode"]),
    )


def evaluate_selection(runs, sheet, rates, limits):
    """For each question fit the model choice only on the other questions."""
    if len(sheet) < 2:
        raise ValueError("at least two questions required")
    used = Counter()
    correct = answered = 0
    for i, key in enumerate(sheet):
        recommendation = select([summary(r, sheet, rates, omit=i) for r in runs], limits)
        if not recommendation:
            used["abstain"] += 1
            continue
        n, mode = recommendation["index"], recommendation["mode"]
        used[f"{n}/{mode}"] += 1
        value = runs[n]["records"][i][mode]["choice"]
        answered += value is not None
        correct += value == key
    return dict(
        questions=len(sheet),
        answered=answered,
        correct=correct,
        percent=round(100 * correct / len(sheet), 2),
        choices=dict(used),
        limits=asdict(limits),
    )
