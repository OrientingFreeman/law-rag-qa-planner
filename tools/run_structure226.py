"""Run without answer keys. Freeze every proof and abstention before scoring."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from . import run_extract220 as base
from .run_extract220 import (
    read,
    digest,
    prior,
    checked,
    private,
    persist,
    truth,
    merge,
    layout_for,
    assertions,
    answer,
    validate,
    PIN,
    LAW_PIN,
    HISTORY,
    load_pool,
    load_cache,
    DATA,
    Timeline,
)
from .prepare_structure226 import load
from law_rag.reasoning.meaning_audit import inspect_loss, summary
from law_rag.reasoning.meaning_review import Reviewer
from law_rag.reasoning.meaning_norm import Norms, statutes
from law_rag.reasoning.meaning_frame import parse

LOCK = DATA / "exam_structure226_lock.json"
STAGES = ("220", "222", "225", "226")


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("meaning_*.py"),
        *(root / "tools").glob("*structure226.py"),
    ]
    return digest([base.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def unchanged(before):
    vector = before["records"]["215"]
    if any(digest(before["records"][s]) != digest(vector) for s in base.VARIANTS):
        raise ValueError("no common baseline")
    return vector


def confirm(text, matches, engine):
    if not matches:
        return []
    # Parse the original and reconstruct the evidence independently of row position.
    again, _ = engine.review(text, "")
    if digest(again) != digest(matches):
        raise ValueError("unstable extraction")
    frame = parse(text).verify(text)
    for p, stage in matches:
        refs = p["trace"]
        if (
            stage not in (222, 225)
            or p["query"] != digest([text, ""])
            or p["frame"] != frame
            or not refs
            or any(r["day"] > engine.tl.day for r in refs)
            or [r["hash"] for r in refs] != p["hashes"]
            or [r["id"] for r in refs] != p["ids"]
        ):
            raise ValueError("unbound proof")
    return [p for p, s in matches]


def evaluate(batch, before, old, inventory, engine, control):
    if any(run["batch"] != digest(batch) or run["year"] != batch["year"] for run in (before, old)):
        raise ValueError("changed batch")
    original = unchanged(before)
    if digest(original) != digest(old["records"]["215"]):
        raise ValueError("baseline drift")
    lookup = {a["claim"]: a for a in old["audit"] if a["result"] != "proved"}
    stream = iter(assertions(batch))
    records = {s: [] for s in STAGES}
    log = []
    methods = Counter()
    status = Counter()
    remaining = Counter()
    kinds = Counter()
    stats = Counter()
    gaps = []
    for row, prev in zip(batch["rows"], original, strict=True):
        lay = layout_for(row)
        vectors = {s: [] for s in STAGES}
        room = []
        for label, c in zip(lay.labels, prev["checks"], strict=True):
            key, d = next(stream)
            if key != c["claim"] or label != c["label"]:
                raise ValueError("misaligned claim")
            for v in vectors.values():
                v.append(c)
            if truth(c) is not None:
                continue
            text, context = d["claim"], d["context"]
            loss = inspect_loss(text, context, lookup[key], inventory)
            if loss["first"] == "held":
                matches = []
                a = dict(status="held")
            else:
                if c.get("review") or c["proofs"] or c["state"] not in ("UNKNOWN", "CONDITIONAL"):
                    raise ValueError("blocked claim")
                matches, a = engine.review(text, context)
                if not context:
                    stats["original_laws_only"] += bool(list(control.match(text)))
                kinds[a["kind"]] += 1
                stats["compound"] += len(a["links"]) > 1
                stats["single"] += len(a["links"]) == 1
            paths = confirm(text, matches, engine)
            status[a["status"]] += 1
            room.append(bool(paths))
            if paths:
                stats["provable"] += 1
                methods[paths[0]["method"]] += 1
                for s in STAGES[1:]:
                    vectors[s][-1] = merge(c, [p for p, n in matches if n <= int(s)])
                if truth(vectors["226"][-1]) is None:
                    raise ValueError("unresolved vote")
            else:
                remaining[loss["first"]] += 1
            log.append(
                dict(
                    claim=key,
                    loss=loss,
                    query=digest([text, context]),
                    analysis=a,
                    paths=digest(paths),
                )
            )
        if room:
            stats["closable"] += all(room)
            gaps.append((len(room), room.count(False)))
        for s, v in vectors.items():
            result = answer(row, lay, v)
            if s == "220" and result != prev["answer"]:
                raise ValueError("baseline answer changed")
            records[s].append(dict(answer=result, checks=v))
    if next(stream, None) or set(lookup) != {a["claim"] for a in log}:
        raise ValueError("incomplete audit")
    if digest(records["225"]) != digest(records["226"]):
        raise ValueError("different verdicts")
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records=records,
        audit=log,
        diagnostics=dict(
            entry=summary(log),
            stats=stats,
            methods=methods,
            status=status,
            kinds=kinds,
            remaining=remaining,
            gaps=Counter(f"{a}-{b}" for a, b in gaps),
        ),
    )


def replay(folder, pool, court, prev, run220, out):
    private(out)
    lock = read(base.LOCK)
    old = read(base.old.LOCK)
    if (
        lock != read(run220 / "lock220")
        or lock["code"] != base.code()
        or lock["role"] != "development"
        or digest(old) != lock["baseline"]
        or read(prev / "lock215") != old
        or old["code"] != base.old.code()
    ):
        raise ValueError("invalid baseline")
    plan = checked(run220 / "plan", lock["plan"])
    extra = load(out)
    docs = checked(court / "court", PIN)
    laws = load_cache(folder / "laws", LAW_PIN)
    history = checked(folder / "historical", HISTORY)
    warnings = load_pool(pool)["warnings"]
    predictions = {}
    for y in prior.YEARS:
        batch = read(pool / str(y))
        if batch["year"] != y:
            raise ValueError("wrong year")
        day = validate(batch)
        before = checked(run220 / f"extract{y}", lock["predictions"][str(y)])
        previous = checked(prev / f"ratio{y}", old["predictions"][str(y)])
        engine = Reviewer(Timeline(docs, day, [], warnings), laws, history, extra)
        r = evaluate(
            batch, before, previous, plan["inventory"], engine, Norms(statutes(laws.values(), day))
        )
        predictions[str(y)] = digest(r)
        persist(out / f"structure{y}", r)
        print(y, r["diagnostics"], flush=True)
        del engine
    result = dict(
        version=226,
        role="development",
        predictions=predictions,
        baseline=digest(lock),
        code=code(),
        supplements=digest(extra),
    )
    persist(out / "lock226", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("folder", "pool", "court", "prev", "run220", "out"):
        p.add_argument(n, type=Path)
    replay(**vars(p.parse_args()))
