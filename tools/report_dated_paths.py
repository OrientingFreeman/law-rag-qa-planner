"""Inspect the primary and alternative paths of a frozen diagnostic run, without keys."""

import argparse
from collections import Counter
from pathlib import Path
from .score_port360 import registered, core, persist, private, digest, LOCK
from .run_port360 import PINS, code
from .run_span348 import flatten


def breakdown(run, packet):
    year = run["year"]
    if (
        packet["certificates"] != PINS[year]
        or packet["code"] != code()
        or packet["paper"] != run["paper"]
        or packet["info"] != run["edition"]
    ):
        raise ValueError("different evidence")
    checks = list(flatten(run["records"]["full"]))
    if {c["query"] for c in checks} != set(packet["answers"]):
        raise ValueError("different query set")
    initial, application, paths = Counter(), Counter(), Counter()
    with_candidates = 0
    for check in checks:
        bundle = packet["answers"][check["query"]]
        detail = bundle["primary"]["detail"]
        report = detail.get("initial", {})
        initial[report.get("stop", "not_applicable")] += 1
        with_candidates += int(report.get("candidates", 0) > 0)
        application[detail.get("application", {}).get("stop", "not_applicable")] += 1
        for side in ("primary", "extra"):
            paths.update(k for k, v in bundle[side]["paths"].items() if v)
    return dict(
        claims=len(checks),
        with_candidates=with_candidates,
        initial=initial,
        application=application,
        nonempty_paths=paths,
        questions=Counter(r["kind"] for r in run["records"]["full"]),
    )


def report(root, out):
    results = {}
    for run in registered(out):
        year = run["year"]
        packet = core.checked(root / "port" / f"channels{year}", run["channels"])
        cert = core.checked(root / "port" / f"cert{year}", PINS[year])
        results[str(year)] = dict(
            breakdown(run, packet),
            verified_units=cert["certificate"]["stats"]["matched"],
        )
    return dict(lock=digest(core.read(LOCK)), years=results)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    private(a.out)
    persist(a.out / "paths360", report(**vars(a)))
