"""304. Open the reference answers only after replay and diagnostic validation."""

import argparse
from collections import Counter
from pathlib import Path
from .run_align304 import (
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
    grade_issues,
    metrics,
    batch,
    key_marks,
    summarize,
    vector,
    delta,
)
from .probes_align304 import extra_prompts, DELIMITER, LABEL


def validate(out):
    lock = core.read(LOCK)
    old = core.read(prior.LOCK)
    if (
        YEARS != (2019, 2020)
        or lock != core.read(out / "lock304")
        or lock["version"] != 304
        or lock["role"] != "development"
        or code() != lock["code"]
        or old["code"] != prior.code()
        or lock["inputs"] != old["inputs"]
        or set(lock["predictions"]) != {"2019", "2020"}
    ):
        raise ValueError("unregistered run")
    checks = core.checked(out / "audit304", lock["audit"])
    runs = []
    for y in YEARS:
        row = core.checked(out / f"align{y}", lock["predictions"][str(y)])
        if (
            row["year"] != y
            or row["batch"] != lock["inputs"][str(y)]["batch"]
            or set(row["records"]) != set(NAMES)
            or row["replay"] != old["predictions"][str(y)]
        ):
            raise ValueError("different replay or incomplete comparison")
        runs.append(row)
    return runs, checks


def diagnostics(checks, docs):
    all_rows = list(checks["matched"].items()) + list(checks["additional"].items())
    if len({docs[k]["ref"] for k, _ in all_rows}) != len(all_rows) or len(
        {r["prompt"] for _, r in all_rows}
    ) != len(all_rows):
        raise ValueError("repeated docket or question")
    matched = grade_issues(checks["matched"], docs)
    additional = checks["additional"]
    correct = answered = 0
    for key, row in additional.items():
        s = docs[key]["issue"]
        i = row["item"]
        if digest(dict(extra_prompts(s))[i]) != row["prompt"]:
            raise ValueError("altered prompt")
        mark = LABEL.search(DELIMITER.split(s)[i])
        if row["value"] is not None:
            if type(row["value"]) is not bool:
                raise ValueError("invalid diagnostic sign")
            answered += 1
            correct += row["value"] is (mark[1] == "적극")
    return dict(
        matched=matched,
        additional=dict(
            total=len(additional),
            answered=answered,
            held=len(additional) - answered,
            agreement=correct,
            disagreement=answered - correct,
        ),
    )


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
                "layouts",
                "transitions",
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
            for a, b in (("298", "304"), ("298_reduced", "304_reduced"))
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
    persist(args.out / "scores304", result)
    print(result["overall"]["304"], result["unregistered"])
