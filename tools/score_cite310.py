"""310. Open the reference answers only after replay and diagnostic validation."""

import argparse
from collections import Counter
from pathlib import Path
from .run_cite310 import (
    YEARS,
    NAMES,
    LOCK,
    prior,
    core,
    code,
    digest,
    persist,
    private,
)
from .score_auto298 import (
    metrics,
    batch,
    key_marks,
    summarize,
    vector,
    delta,
)
from .score_align304 import diagnostics


def validate(out):
    lock = core.read(LOCK)
    old = core.read(prior.LOCK)
    if (
        YEARS != (2019, 2020)
        or lock != core.read(out / "lock310")
        or lock["version"] != 310
        or lock["role"] != "development"
        or code() != lock["code"]
        or old["code"] != prior.code()
        or lock["inputs"] != old["inputs"]
        or set(lock["predictions"]) != {"2019", "2020"}
    ):
        raise ValueError("unregistered run")
    checks = core.checked(out / "audit310", lock["audit"])
    runs = []
    for y in YEARS:
        row = core.checked(out / f"cite{y}", lock["predictions"][str(y)])
        if (
            row["year"] != y
            or row["batch"] != lock["inputs"][str(y)]["batch"]
            or set(row["records"]) != set(NAMES)
            or row["replay"] != old["predictions"][str(y)]
        ):
            raise ValueError("different replay or incomplete comparison")
        runs.append(row)
    return runs, checks


def score(folder, court, supplement, out):
    private(out)
    runs, checks = validate(out)
    docs = core.checked(court / "court", core.src.PIN)
    docs.update(core.checked(supplement / "supplement", core.src.SUPPLEMENT))
    years, indices = {}, {}
    rows = {name: [] for name in NAMES}
    for run in runs:
        y = run["year"]
        exam = batch(folder, y)
        if digest(exam) != run["batch"]:
            raise ValueError("different exam")
        core.validate(exam)
        keys = key_marks((folder / f"{y}.html").read_bytes(), len(exam["rows"]))
        years[str(y)] = {}
        for name in NAMES:
            pairs = list(zip(exam["rows"], run["records"][name], keys, strict=True))
            years[str(y)][name] = metrics(pairs)
            rows[name].extend(pairs)
        indices[str(y)] = {
            k: run[k]
            for k in (
                "manifest",
                "statuses",
                "links",
                "breakdown",
                "editions",
                "challenges",
                "additions",
            )
        }
        indices[str(y)]["application"] = Counter(
            a["review280"]["automatic"] for a in run["audit"]
        )
    return dict(
        lock=digest(core.read(LOCK)),
        years=years,
        overall={k: summarize(v) for k, v in rows.items()},
        transitions={
            a: delta(vector(runs, a), vector(runs, b))
            for a, b in (("304", "310"), ("304_reduced", "310_reduced"))
        },
        indices=indices,
        unregistered=diagnostics(checks, docs),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "court", "supplement", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = score(**vars(args))
    persist(args.out / "scores310", result)
    print(result["overall"]["310"], result["unregistered"])
