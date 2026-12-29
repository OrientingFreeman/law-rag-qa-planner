"""Score a locked batch only. No corrections or per-item key disclosure."""

import argparse
from collections import Counter
import json
from pathlib import Path

from tools.transfer_exam import layout, MANIFEST, check, digest, units
from tools.freeze_transfer import MODES


def answers(text):
    rows = [
        l.split()[3:] for l in text.splitlines() if l.split()[:3] == ["61", "형사소송법", "7급"]
    ]
    if len(rows) != 1 or len(rows[0]) != 25 or not set(rows[0]) <= set("1234"):
        raise ValueError("ambiguous key")
    return list(map(int, rows[0]))


def measure(rows, keys, excluded):
    origins = Counter()
    correct = answered = n = complete_correct = 0
    for i, (row, key) in enumerate(zip(rows, keys, strict=True), 1):
        if i in excluded:
            continue
        n += 1
        origins.update(row["origins"])
        answered += row["choice"] is not None
        correct += row["choice"] == key
        complete_correct += row["choice"] == key and not {"held", "conflict"}.intersection(
            row["origins"]
        )
    count = sum(origins.values())
    decided = count - origins["held"] - origins["conflict"]
    return dict(
        questions=n,
        answered=answered,
        correct=correct,
        correct_with_all_units_decided=complete_correct,
        units=count,
        decided=decided,
        origins=dict(origins),
        passed=decided * 100 > 80 * count and correct * 100 > 70 * n,
    )


def score(batch, prediction, lock, keyfile):
    check(batch)
    if (
        digest(prediction) != lock
        or prediction["batch"] != digest(batch)
        or set(prediction["results"]) != set(MODES)
    ):
        raise ValueError("freeze mismatch")
    for rows in prediction["results"].values():
        for row, q in zip(rows, batch["rows"], strict=True):
            if (
                len(row["truths"]) != len(units(q))
                or any(
                    (t is None) != (o in ("held", "conflict"))
                    or (t is not None and type(t) is not bool)
                    for t, o in zip(row["truths"], row["origins"], strict=True)
                )
                or len(row["origins"]) != len(units(q))
            ):
                raise ValueError("missing units")
    keys = answers(layout(keyfile, json.loads(MANIFEST.read_text())["key"]))
    return {
        name: {k: measure(v, keys, exclude) for k, v in prediction["results"].items()}
        for name, exclude in [("all", []), ("without_overlaps", batch["overlaps"])]
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("paper", "frozen", "key"):
        p.add_argument(name, type=Path)
    p.add_argument("--lock", required=True)
    a = p.parse_args()
    print(
        json.dumps(
            score(json.loads(a.paper.read_text()), json.loads(a.frozen.read_text()), a.lock, a.key),
            indent=2,
        )
    )
