"""354. Check every registered prediction before opening any answer table."""

import argparse
from collections import Counter
from pathlib import Path
from .prepare_trial354 import paper
from .run_trial354 import core, YEARS, YEAR, code, LOCK, span, digest, persist, private
from .score_cite310 import batch, key_marks, summarize, vector, delta


def validate(root, out):
    lock = core.read(LOCK)
    if (
        lock != core.read(out / "lock354")
        or lock["version"] != 354
        or lock["transfer"] != YEAR
        or lock["development"] != list(span.YEARS)
        or lock["prior"] != digest(core.read(span.LOCK))
        or lock["code"] != code()
        or set(lock["predictions"]) != set(map(str, YEARS))
    ):
        raise ValueError("unregistered prediction lock")
    runs = []
    old = []
    for year in YEARS:
        item = core.checked(out / f"trial{year}", lock["predictions"][str(year)])
        names = {"standalone"}
        if year != YEAR:
            old.append(
                core.checked(
                    root / f"span{year}", core.read(span.LOCK)["predictions"][str(year)]
                )
            )
            names.update(("full", "reduced"))
        if (
            item["year"] != year
            or set(item["records"]) != names
            or not all(c["ok"] for c in item["controls"])
        ):
            raise ValueError("changed comparison")
        runs.append(item)
    cohort = [s["claim"] for r in runs for s in r["diagnostics"]]
    if len(cohort) != 38 or len(set(cohort)) != 38 or runs[0]["diagnostics"]:
        raise ValueError("changed development cohort")
    return runs, old


def score(folder, root, out, source):
    runs, old = validate(root, out)
    years = {}
    groups = {}
    for run in runs:
        year = run["year"]
        if year == YEAR:
            raw = source.read_bytes()
            rows = paper(raw)
        else:
            rows = batch(folder, year)["rows"]
            raw = (folder / f"{year}.html").read_bytes()
        if digest(rows) != run["paper"]:
            raise ValueError("changed questions")
        keys = key_marks(raw, len(rows))
        year_result = {}
        for name, records in run["records"].items():
            pairs = list(zip(rows, records, keys, strict=True))
            year_result[name] = summarize(pairs)
            if year != YEAR:
                groups.setdefault(name, []).extend(pairs)
        years[str(year)] = year_result
    diag = [s for r in runs for s in r["diagnostics"]]
    return dict(
        lock=digest(core.read(LOCK)),
        years=years,
        development={name: summarize(pairs) for name, pairs in groups.items()},
        transitions={
            name: delta(vector(old, prior), vector(runs[1:], name))
            for name, prior in (("full", "348"), ("reduced", "348_reduced"))
        },
        controls=Counter(c["kind"] for run in runs for c in run["controls"]),
        barriers=Counter(s["barrier"] for s in diag),
        recovered=Counter(s["barrier"] for s in diag if s["recovered"]),
        cutoffs={str(r["year"]): r["info"] for r in runs},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "root", "out", "source"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    private(args.out)
    persist(args.out / "scores354", score(**vars(args)))
