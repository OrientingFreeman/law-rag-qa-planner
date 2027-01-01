"""Post-freeze diagnostics. Reads answer-free inputs and registered predictions only."""

import argparse
from collections import Counter
from pathlib import Path
from law_rag.reasoning.syntax322_standard import analyze
from .prepare_trial354 import DAY, YEAR, checked, requests
from .run_trial354 import core, digest, persist, private
from .score_trial354 import validate


def breakdown(rows, day, run):
    if digest(rows) != run["paper"] or day != run["info"]["day"]:
        raise ValueError("different input")
    stops, grammar, formats = Counter(), Counter(), Counter()
    for (layout, group), record in zip(
        requests(rows, day), run["records"]["standalone"], strict=True
    ):
        failed = False
        for (label, key, q), c in zip(group, record["checks"], strict=True):
            if (c["label"], c["claim"], c["query"]) != (label, key, q.key):
                raise ValueError("different proposition")
            if q.hold and (q.hold != c["stop"] or c["state"] != "UNKNOWN"):
                raise ValueError("ignored task restriction")
            failed |= q.hold == "unknown_task"
            stops[c["stop"]] += 1
            if c["stop"] == "unresolved":
                grammar[analyze(q)[1]] += 1
        if failed:
            formats[str(len(layout.labels))] += 1
    return dict(
        stops=stops, unresolved_syntax=grammar, unsupported_by_group_size=formats
    )


def report(pool, root, out):
    runs, _ = validate(root, out)
    results = {}
    for run in runs:
        y = run["year"]
        if y == YEAR:
            rows, day = checked(core.read(root / "input/paper")), DAY
        else:
            batch, day = core.subjects(pool, y)
            rows = batch["rows"]
        results[str(y)] = breakdown(rows, day, run)
    return dict(lock=digest(core.read(out / "lock354")), years=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("pool", "root", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    private(args.out)
    persist(args.out / "stops354", report(**vars(args)))
