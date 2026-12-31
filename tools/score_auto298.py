"""298. Verify all registered predictions before reading development labels."""

import argparse
from collections import Counter
from pathlib import Path
import re
from law_rag.reasoning.ratio_sections import sections
from .run_auto298 import YEARS, NAMES, LOCK, prior, core, code, digest, persist, private
from .score_transfer292 import metrics
from .score_joint190 import batch, key_marks, summarize, vector, delta
from .probes_auto298 import unique_questions


def validate(out, previous):
    lock, old = core.read(LOCK), core.read(prior.LOCK)
    if (
        YEARS != (2019, 2020)
        or lock != core.read(out / "lock298")
        or lock["version"] != 298
        or lock["role"] != "development"
        or code() != lock["code"]
        or old["code"] != prior.code()
        or lock["inputs"] != old["inputs"]
        or set(lock["predictions"]) != {"2019", "2020"}
    ):
        raise ValueError("unregistered run")
    checks = core.checked(out / "audit298", lock["audit"])
    runs = []
    for y in YEARS:
        run = core.checked(out / f"auto{y}", lock["predictions"][str(y)])
        replay = core.checked(previous / f"transfer{y}", old["predictions"][str(y)])
        if (
            run["year"] != y
            or run["batch"] != lock["inputs"][str(y)]["batch"]
            or set(run["records"]) != set(NAMES)
            or run["records"]["292"] != replay["records"]["292"]
            or run["records"]["292_reduced"]
            != replay["records"]["292_without_no_specialists"]
        ):
            raise ValueError("changed replay or missing arm")
        runs.append(run)
    return runs, checks


def grade_issues(issues, docs):
    answered = correct = 0
    for key, row in issues.items():
        doc = docs[key]
        item = row["item"]
        if digest(dict(unique_questions(doc))[item]) != row["prompt"]:
            raise ValueError("changed masked issue")
        raw = dict(sections(doc["issue"]))[item]
        label = re.search(r"\(\s*(적극|소극)\s*\)$", raw)
        if not label or (row["value"] is not None and type(row["value"]) is not bool):
            raise ValueError("malformed diagnostic")
        if row["value"] is not None:
            answered += 1
            correct += row["value"] is (label[1] == "적극")
    return dict(
        total=len(issues),
        answered=answered,
        held=len(issues) - answered,
        agreement=correct,
        disagreement=answered - correct,
    )


def score(folder, court, supplement, previous, out):
    private(out)
    runs, checks = validate(out, previous)
    docs = core.checked(court / "court", core.src.PIN)
    docs.update(core.checked(supplement / "supplement", core.src.SUPPLEMENT))
    diagnostics = grade_issues(checks.pop("issues"), docs)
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
            for k in ("manifest", "statuses", "edges", "documents", "licensed")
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
            for a, b in (("292", "298"), ("292_reduced", "298_reduced"))
        },
        indices=indices,
        unregistered=dict(**checks, masked_issues=diagnostics),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "court", "supplement", "previous", "out"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    result = score(**vars(args))
    persist(args.out / "scores298", result)
    print(result["overall"]["298"], result["unregistered"])
