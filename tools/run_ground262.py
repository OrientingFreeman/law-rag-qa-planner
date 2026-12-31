"""Freeze complete development vectors before using scoring material."""

import argparse
from collections import Counter
from pathlib import Path
from hashlib import sha256
from . import run_semantics256 as base
from .run_semantics256 import (
    prior,
    checked,
    read,
    private,
    persist,
    digest,
    truth,
    merge,
    answer,
    layout_for,
    assertions,
    DATA,
    PIN,
    LAW_PIN,
    HISTORY,
    load_pool,
    load_cache,
    Timeline,
)
from .run_structure226 import validate
from .prepare_compound244 import PIN as SUPPLEMENT
from law_rag.reasoning.compound_sources import Book

from .prepare_ground262 import load, PINS
from .pairs_semantics256 import cases
from law_rag.reasoning.ground262_graph import Graph
from law_rag.reasoning.ground262_apply import Apply, scenario
from law_rag.reasoning import doctrine_topics, exam_commentary, reuse_crosscheck

LOCK = DATA / "exam_ground262_lock.json"
STAGES = ("256", "262")


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("ground262_*.py"),
        *(root / "tools").glob("*ground262.py"),
        *(Path(m.__file__) for m in (doctrine_topics, exam_commentary, reuse_crosscheck)),
    ]
    return digest([base.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def fact_checks(engine):
    # Source round trips are integration controls, not an independent test set.
    totals = Counter()
    for key, r in engine.graph.rules.items():
        facts = scenario(r)
        if not facts:
            continue
        totals["rules"] += 1

        def uses(f):
            text = ". ".join((*f, r.effect))
            return any(p["node"] == key and p["truth"] for p in engine.review(text))

        totals["reapplied"] += int(uses(facts))
        for i in range(len(facts)):
            totals["deletions"] += 1
            totals["unsafe"] += int(uses(facts[:i] + facts[i + 1 :]))
    if totals["unsafe"]:
        raise ValueError("a required condition was dropped")
    return totals


def run(batch, before, engine):
    stream = iter(assertions(batch))
    original = before["records"]["256"]
    audit = {r["claim"]: r for r in before["audit"]}
    current = []
    log = []
    methods = Counter()
    statuses = Counter()
    graph = engine.graph
    for row, prev in zip(batch["rows"], original, strict=True):
        layout = layout_for(row)
        checks = []
        for label, c in zip(layout.labels, prev["checks"], strict=True):
            k, d = next(stream)
            if c["claim"] != k or c["label"] != label or d["day"] != graph.day:
                raise ValueError("detached claim")
            checks.append(c)
            paths = []
            state = audit[k]["state"]
            if state != "held" and not d["context"] and not c.get("review"):
                raw = d["claim"]
                if truth(c) is None and (
                    c["proofs"] or c["state"] not in ("UNKNOWN", "CONDITIONAL")
                ):
                    raise ValueError("blocked decision")
                paths = engine.review(raw)
                for path in paths:
                    rule = graph.validate(path["node"])
                    if (
                        path["query"] != digest([raw, ""])
                        or path["trace"] != list(rule.authority)
                        or path["conditions"] != [digest(x) for x in rule.conditions]
                        or any(t["day"] > graph.day for t in path["trace"])
                    ):
                        raise ValueError("unbound inference")
                if paths:
                    methods[paths[0]["method"]] += 1
                    if truth(c) is None:
                        checks[-1] = merge(c, paths)
                        if truth(checks[-1]) is None:
                            raise ValueError("ambiguous decision")
                    elif truth(c) != paths[0]["truth"]:
                        raise ValueError("conflict with prior")
            if truth(c) is None:
                statuses["proved" if paths else "held" if state == "held" else "unmatched"] += 1
            log.append(
                dict(
                    claim=k,
                    status="proved" if paths else "held" if state == "held" else "unmatched",
                    evidence=digest(paths),
                )
            )
        if answer(row, layout, prev["checks"]) != prev["answer"]:
            raise ValueError("baseline drift")
        current.append(dict(answer=answer(row, layout, checks), checks=checks))
    if next(stream, None) or len(log) != len(audit) or set(audit) != {x["claim"] for x in log}:
        raise ValueError("missing proposition")
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records={"256": original, "262": current},
        audit=log,
        diagnostics=dict(
            graph=graph.stats(), methods=methods, status=statuses, controls=fact_checks(engine)
        ),
    )


def independent(engine, data):
    outputs = {}
    for k, (split, _, kind, _, text, _) in data.items():
        # These two variants use artificial premises that are not law.
        if split != "evaluation" or kind in ("exception", "condition"):
            continue
        paths = engine.review(text)
        outputs[k] = dict(
            query=digest(text),
            value=paths[0]["truth"] if paths else None,
            citations=sorted({i for p in paths for i in p["ids"]}),
            proof=digest(paths),
        )
    return outputs


def replay(folder, pool, court, supplement, prev, source, out, notes=None):
    private(out)
    lock = read(base.LOCK)
    if (
        tuple(prior.YEARS) != (2019, 2020)
        or lock != read(prev / "lock256")
        or lock["role"] != "development"
        or lock["code"] != base.code()
        or lock["baseline"] != digest(read(base.base.LOCK))
    ):
        raise ValueError("unregistered baseline")
    docs = checked(court / "court", PIN)
    extra = checked(supplement / "supplement", SUPPLEMENT)
    if docs.keys() & extra.keys():
        raise ValueError("duplicate supplement")
    docs.update(extra)
    decisions = load(source)
    laws = load_cache(folder / "laws", LAW_PIN)
    history = checked(folder / "historical", HISTORY)
    history += [v for v in laws.values() if v["law"] == "001671" and v["day"] > history[-1]["day"]]
    warnings = load_pool(pool)["warnings"]
    predictions = {}
    for y in prior.YEARS:
        batch = read(pool / str(y))
        day = validate(batch)
        previous = checked(prev / f"semantic{y}", lock["predictions"][str(y)])
        if batch["year"] != y or previous["batch"] != digest(batch) or previous["year"] != y:
            raise ValueError("wrong exam")
        book = Book(Timeline(docs, day, [], warnings), history)
        engine = Apply(Graph(book, decisions, read(notes / str(y)) if notes else []))
        r = run(batch, previous, engine)
        predictions[str(y)] = digest(r)
        print(y, r["diagnostics"], flush=True)
        persist(out / f"ground{y}", r)
        del book
    data = cases(folder)
    if digest(data) != lock["pairs"]:
        raise ValueError("different challenge set")
    outputs = independent(engine, data)
    persist(out / "application", outputs)
    result = dict(
        version=262,
        role="development",
        baseline=digest(lock),
        code=code(),
        predictions=predictions,
        supplement=SUPPLEMENT,
        decisions=PINS,
        application=digest(outputs),
    )
    persist(out / "lock262", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool", "court", "supplement", "prev", "source", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--notes", type=Path)
    replay(**vars(p.parse_args()))
