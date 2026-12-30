"""Recompute 179–181 in isolation or on a frozen 175 baseline. Never consume labels."""

from pathlib import Path
from hashlib import sha256
import argparse
from .prepare_rebuttal import (
    POOL,
    load_pool,
    assertions,
    prior,
    layout_for,
    validate,
    read,
    digest,
    persist,
)
from .run_proof175 import freeze, DATA, fingerprint, complete
from .collect_balance import collect, MODELS
from law_rag.reasoning.exam_editions import LAW_PIN, load_cache
from law_rag.reasoning.exam_case_transfer import allegations
from law_rag.reasoning.exam_commentary import requested
from law_rag.reasoning.exam_authority_review import SECONDARY
from law_rag.reasoning.exam_decisions import category
from law_rag.reasoning.rebuttal import examine, resolve, stress
from law_rag.reasoning.rebuttal_search import CounterSearch, dated


def version():
    root = Path(__file__).resolve().parents[1]
    names = [
        "tools/" + n + ".py"
        for n in (
            "prepare_rebuttal",
            "collect_balance",
            "run_rebuttal181",
            "score_rebuttal181",
            "run_proof175",
            "collect_isolation",
        )
    ]
    names += [
        "law_rag/reasoning/" + n + ".py"
        for n in (
            "rebuttal",
            "rebuttal_search",
            "rebuttal_alignment",
            "label_balance",
            "model_isolation",
            "evidence_panel",
        )
    ]
    return digest([fingerprint(), {n: sha256((root / n).read_bytes()).hexdigest() for n in names}])


def baseline(folder, y):
    prior.registered(y)
    if folder is None:
        return
    r = read(folder / f"experiment{y%100}")
    if freeze(r) != read(DATA / f"exam_proof175_lock_{y}.json"):
        raise ValueError("changed baseline")
    return r


def decide(b, index, base=None):
    if validate(b) != index.day.isoformat():
        raise ValueError("wrong exam date")
    stream = iter(assertions(b))
    records = []
    originals = base["records"] if base else [None] * len(b["rows"])
    for row, old in zip(b["rows"], originals, strict=True):
        layout = layout_for(row)
        relative = layout.kind == "single" and "가장" in row[0]
        if old:
            relative = relative or old["relative"]
            if complete(layout, old["checks"], relative) != old["arms"]["complete175"]:
                raise ValueError("different baseline choice")
        blocked = bool(
            relative
            or not layout.patterns
            or category(row[0])
            or set(requested(row[0])) & (SECONDARY | {"constitutional"})
        )
        checks = []
        audit = []
        for i, label in enumerate(layout.labels):
            key, data = next(stream)
            text = data["claim"]
            previous = old["checks"][i] if old else None
            report = examine(
                index, text, bool(blocked or data["context"] or allegations(text)), claim_id=key
            )
            checks.append(resolve(label, key, report, previous))
            audit.append(report)
        answer = complete(layout, checks, relative)
        records.append(dict(checks=checks, audit=audit, answer=answer))
    if next(stream, None) is not None:
        raise ValueError("claim count")
    return dict(
        batch=digest(b),
        year=b["year"],
        records=records,
        units=len(index.units),
        eligible=sum(u.eligible for u in index.units.values()),
        baseline=digest(base) if base else None,
    )


def papers(folder, out, base=None):
    pool = load_pool(out)
    laws = load_cache(folder / "laws", LAW_PIN)
    runs = []
    for y in prior.YEARS:
        b = read(out / str(y))
        if b["year"] != y:
            raise ValueError("misrouted exam")
        day = validate(b)
        idx = CounterSearch(dated(pool["cases"], pool["warnings"], laws, day), day)
        result = decide(b, idx, baseline(base, y))
        if y == max(prior.YEARS):
            result["controls"] = stress(idx)
        runs.append(result)
        del idx
    return runs


def replay(folder, out, base=None, check=True):
    runs = papers(folder, out, base)
    mode = "integrated" if base else "isolated"
    reports = {}
    for name in MODELS:
        report = collect(load_pool(out), out, name)
        persist(out / name, report, True)
        reports[name] = report
    lock = dict(
        version=181,
        role="development_" + mode,
        code=version(),
        pool=POOL,
        laws=LAW_PIN,
        predictions={str(r["year"]): digest(r) for r in runs},
        model_runs={k: digest(v) for k, v in reports.items()},
    )
    persist(out / (mode + "_lock"), lock, check)
    return lock, runs, reports


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("freeze", "verify"))
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--base", type=Path)
    a = p.parse_args()
    replay(a.folder, a.out, a.base, a.mode == "verify")
