"""Lock diagnosis and proof vectors for the two registered development exams, before scoring."""

from pathlib import Path
from collections import Counter
from hashlib import sha256
import argparse
from time import perf_counter
from . import run_doctrine194 as old
from .run_doctrine194 import (
    prior,
    prior_run,
    read,
    digest,
    checked,
    persist,
    validate,
    assertions,
    truth,
    complete,
    layout_for,
    private,
    DATA,
    Authorities,
    load_pool,
    load_cache,
    LAW_PIN,
    Timeline,
    PIN,
)
from .prepare_inference204 import HISTORY
from .propose_inference204 import packets
from law_rag.reasoning.inference_engine import Reasoner
from law_rag.reasoning.inference_audit import inspect, summarize
from law_rag.reasoning.inference_advice import advice

STAGES = tuple(range(194, 205))
LOCK = DATA / "exam_inference204_lock.json"


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("inference_*.py"),
        *(root / "tools").glob("*inference204.py"),
    ]
    return digest([old.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def diagnose(batch, base, rules):
    if any(
        record["batch"] != digest(batch) or record["year"] != batch["year"]
        for record in (base, rules)
    ):
        raise ValueError("invalid cohort")
    reports = []
    search = {a["claim"]: a for a in base["audit"]}
    stream = iter(assertions(batch))
    for row, orig, r in zip(batch["rows"], base["records"]["194"], rules["records"], strict=True):
        for label, c, a in zip(layout_for(row).labels, orig["checks"], r["audit"], strict=True):
            tag, d = next(stream)
            if label != c["label"] or tag != c["claim"]:
                raise ValueError("misaligned label")
            report = inspect(tag, d, c, a, search.get(tag))
            if report:
                reports.append(report)
    if next(stream, None) is not None:
        raise ValueError("extra assertion")
    return reports


def evaluate(batch, base, rules, diagnostic, reasoner, responses):
    rows = {str(s): [] for s in STAGES}
    stream = iter(assertions(batch))
    unresolved = {r["claim"]: r for r in diagnostic}
    audit = []
    choices = Counter()
    pilot = Counter()
    for row, orig, r in zip(batch["rows"], base["records"]["194"], rules["records"], strict=True):
        lay = layout_for(row)
        checks = {s: [] for s in STAGES}
        for c, a in zip(orig["checks"], r["audit"], strict=True):
            tag, d = next(stream)
            text = d["claim"]
            packet = responses.get(digest(text))
            if packet:
                focus = advice(text, packet)
                pilot[focus.kind if focus else "skip"] += 1
            report = unresolved.get(tag)
            if report and not report["held"]:
                added, log = reasoner.apply(
                    c, text, d["context"], [i["id"] for i in a["candidates"]], packet
                )
                audit.append(dict(claim=tag, **log))
                if packet:
                    scope = log["focus"]["scope"]
                    choices[scope["kind"] if scope else "skip"] += 1
            else:
                added = {}
            for stage in STAGES:
                checks[stage].append(added.get(stage, c))
        for stage, vector in checks.items():
            answer = complete(lay, vector, lay.kind == "single" and "가장" in row[0])
            if stage == 194 and answer != orig["answer"]:
                raise ValueError("baseline answer drift")
            if answer is not None and any(truth(c) is None for c in vector):
                raise ValueError("partial verdict")
            rows[str(stage)].append(dict(answer=answer, checks=vector))
    counts = summarize(diagnostic, sum(truth(c) is None for r in rows["194"] for c in r["checks"]))
    counts.update(
        compiled=len(reasoner.engine.rules),
        concept_links=len(reasoner.concepts.bound),
        searched=len(audit),
        qwen=choices,
        pilot=pilot,
        new_candidates=sum(len(r["additional"]) for r in audit),
    )
    counts["methods"] = Counter(
        p["method"]
        for rec in rows["204"]
        for c in rec["checks"]
        if c["claim"] in unresolved and truth(c) is not None
        for p in c["proofs"]
    )
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records=rows,
        diagnosis=diagnostic,
        audit=audit,
        diagnostics=counts,
    )


def replay(folder, pool_dir, rules, previous, out):
    private(out)
    baseline = read(old.LOCK)
    if baseline != read(previous / "lock194") or baseline["code"] != old.code():
        raise ValueError("different baseline")
    cases = checked(previous / "court", PIN)
    history = checked(folder / "historical", HISTORY)
    model = packets(pool_dir, out)
    laws = load_cache(folder / "laws", LAW_PIN)
    pool = load_pool(pool_dir)
    inventory = checked(rules / "opinions", prior_run.INVENTORY)
    forecasts = {}
    profiles = {}
    totals = Counter()
    for y in prior.YEARS:
        started = perf_counter()
        batch = read(pool_dir / str(y))
        day = validate(batch)
        before = checked(previous / f"expanded{y}", baseline["predictions"][str(y)])
        old_rules = checked(rules / f"rules{y}", read(prior_run.LOCK)["predictions"][str(y)])
        diagnostic = diagnose(batch, before, old_rules)
        totals.update(p["reason"] for p in diagnostic)
        profiles[str(y)] = digest(diagnostic)
        persist(out / f"diagnosis{y}", diagnostic)
        graph = Authorities(day, laws, pool["cases"], pool["warnings"], inventory)
        dated = Timeline(cases, day, [], pool["warnings"])
        versions = history + [
            v
            for v in laws.values()
            if v["law"] == "001671" and v["day"] > history[-1]["day"] and v["day"] <= day
        ]
        engine = Reasoner(graph, dated, versions)
        ready = perf_counter()
        run = evaluate(batch, before, old_rules, diagnostic, engine, model["responses"])
        print(y, run["diagnostics"], flush=True)
        print(
            "setup_s",
            round(ready - started, 3),
            "evaluate_s",
            round(perf_counter() - ready, 3),
            flush=True,
        )
        persist(out / f"inference{y}", run)
        forecasts[str(y)] = digest(run)
    print("diagnosis", dict(totals))
    lock = dict(
        version=204,
        role="development",
        code=code(),
        baseline=digest(baseline),
        history=HISTORY,
        pilot=digest(model),
        diagnosis=profiles,
        predictions=forecasts,
    )
    persist(out / "lock204", lock)
    return lock


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool_dir", "rules", "previous", "out"):
        p.add_argument(name, type=Path)
    replay(**vars(p.parse_args()))
