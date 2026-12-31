"""Run the same independent route before comparing with the locked cumulative baseline."""

from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse
from . import fresh268 as source
from .fresh268 import (
    YEARS,
    base,
    read,
    checked,
    persist,
    digest,
    private,
    Book,
    Timeline,
    validate,
    layout_for,
)
from .run_ground262 import Graph, truth, DATA
from .probe268 import scenarios
from law_rag.reasoning.trial268_review import Review, assignment, bind_check, render

STAGES = ("262", "source", "independent", "268")
LOCK = DATA / "exam_trial268_lock.json"


def code():
    root = Path(__file__).resolve().parents[1]
    paths = [*(root / "law_rag/reasoning").glob("trial268_*.py"), *(root / "tools").glob("*268.py")]
    return digest([source.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in paths}])


def challenge(engine):
    outputs = {}
    for _, text, ctx, _ in scenarios():
        k = digest([text, ctx])
        if k in outputs:
            raise ValueError("duplicate probe")
        paths, log = engine.review(text, ctx)
        outputs[k] = dict(
            value=paths[0]["truth"] if paths else None, evidence=digest(paths), stop=log["stop"]
        )
    return outputs


def collect(engine, batch, reverse=False):
    records = {}
    for row in batch["rows"]:
        raw = layout_for(row)
        layout, goal = assignment(row[0], raw)
        for label, original in zip(raw.labels, raw.claims, strict=True):
            records[digest([row[0], label, original])] = goal
    tasks = list(source.queries(batch))
    outputs = {}
    for key, d, blocked in reversed(tasks) if reverse else tasks:
        goal = records[key]
        if blocked and not goal:
            result = ([], dict(stop="scope"))
        else:
            result = engine.review(d["claim"], d["context"], goal)
        outputs[key] = result
    if len(outputs) != len(tasks):
        raise ValueError("duplicate assertion")
    return outputs


def audit_permutation(layout, checks, answer):
    # Reverse the labels of independently judged direct choices. Only the answer index moves.
    if layout.kind != "single" or len(layout.labels) != 4:
        return False
    ordered = [dict(c, label=l) for l, c in zip(layout.labels, reversed(checks), strict=True)]
    flipped = render(layout, ordered)
    if flipped != (None if answer is None else 5 - answer):
        raise ValueError("order-dependent selection")
    return True


def assemble(batch, fresh, paths, previous):
    if (
        fresh["batch"] != digest(batch)
        or fresh["code"] != source.code()
        or fresh["day"] != validate(batch)
    ):
        raise ValueError("unbound replay")
    if previous["batch"] != digest(batch) or previous["year"] != batch["year"]:
        raise ValueError("unbound baseline")
    records = {s: [] for s in STAGES}
    audit = []
    counts = Counter()
    permuted = 0
    expected = {
        k: digest([d["claim"], d["context"], d["day"]]) for k, d, _ in source.queries(batch)
    }
    seen = set()
    for row, old in zip(batch["rows"], previous["records"]["262"], strict=True):
        original = layout_for(row)
        layout, goal = assignment(row[0], original)
        vectors = {s: [] for s in STAGES}
        for label, raw, prior in zip(layout.labels, layout.claims, old["checks"], strict=True):
            k = digest([row[0], label, raw])
            if prior["claim"] != k or prior["label"] != label or k in seen:
                raise ValueError("misaligned baseline")
            seen.add(k)
            direct = fresh["decisions"][k]
            c = direct["check"]
            if (
                c["claim"] != expected[k]
                or truth(c) != direct["log"]["conclusion"]
                or c["label"] != "_"
                or c["claim"] != direct["log"]["query"]
                or digest(c["proofs"]) != direct["log"]["evidence"]
            ):
                raise ValueError("misaligned independent result")
            c = dict(c, label=label, claim=k)
            additions, report = paths[k]
            for name, check in (("source", c), ("262", prior)):
                vectors[name].append(check)
            new = bind_check(c, additions)
            combined = bind_check(prior, additions)
            if truth(prior) is not None and truth(combined) != truth(prior):
                raise ValueError("contradiction with prior evidence")
            if (
                truth(new) is not None
                and truth(combined) is not None
                and truth(new) != truth(combined)
            ):
                raise ValueError("independent disagreement")
            vectors["independent"].append(new)
            vectors["268"].append(combined)
            if truth(prior) is None:
                if truth(combined) is not None:
                    counts[additions[0]["method"]] += 1
                else:
                    counts["hold_" + report["stop"]] += 1
            audit.append(
                dict(
                    claim=k,
                    task=goal,
                    source=direct["log"],
                    application=report,
                    previous=digest(prior),
                    paths=digest(additions),
                )
            )
        for stage, v in vectors.items():
            lay = original if stage == "262" else layout
            answer = render(lay, v, lay.kind == "single" and "가장" in row[0])
            if stage == "268" and "가장" not in row[0]:
                permuted += int(audit_permutation(lay, v, answer))
            if stage == "262" and answer != old["answer"]:
                raise ValueError("baseline answer drift")
            records[stage].append(dict(answer=answer, checks=v))
    if seen != paths.keys() or seen != fresh["decisions"].keys():
        raise ValueError("incomplete audit")
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records=records,
        audit=audit,
        diagnostics=dict(
            from_unresolved=counts,
            cold=Counter(r["source"]["stop"] for r in audit),
            standalone=len(seen),
            permuted=permuted,
            goals=sum(bool(r["task"]) for r in audit),
        ),
    )


def replay(folder, pool, court, supplement, decisions, raw, reverse, prior, out):
    private(out)
    if raw.samefile(reverse):
        raise ValueError("use independent replay directories")
    baseline = read(base.LOCK)
    if (
        YEARS != (2019, 2020)
        or baseline["role"] != "development"
        or baseline["code"] != base.code()
        or read(prior / "lock262") != baseline
    ):
        raise ValueError("invalid comparison")
    docs, _, history, _, warnings, decisions = source.materials(
        folder, pool, court, supplement, decisions
    )
    predictions = {}
    inputs = {}
    for y in YEARS:
        batch = read(pool / str(y))
        if batch["year"] != y:
            raise ValueError("invalid year")
        day = validate(batch)
        book = Book(Timeline(docs, day, [], warnings), history)
        engine = Review(book, Graph(book, decisions))
        fresh = read(raw / f"fresh{y}")
        inputs[str(y)] = digest(fresh)
        checked(reverse / f"fresh{y}", digest(fresh))
        paths = collect(engine, batch)
        if paths != collect(engine, batch, True):
            raise ValueError("order dependence")
        # Only now open the historical vector for the cumulative arm.
        old = checked(prior / f"ground{y}", baseline["predictions"][str(y)])
        result = assemble(batch, fresh, paths, old)
        print(y, result["diagnostics"], flush=True)
        predictions[str(y)] = digest(result)
        persist(out / f"trial{y}", result)
        del book
    probes = challenge(engine)
    persist(out / "probe268", probes)
    persist(
        out / "lock268",
        dict(
            version=268,
            role="development",
            code=code(),
            baseline=digest(baseline),
            predictions=predictions,
            inputs=inputs,
            probes=digest(probes),
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in (
        "folder",
        "pool",
        "court",
        "supplement",
        "decisions",
        "raw",
        "reverse",
        "prior",
        "out",
    ):
        p.add_argument(name, type=Path)
    replay(**vars(p.parse_args()))
