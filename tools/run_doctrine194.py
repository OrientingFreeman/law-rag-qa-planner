"""Replay the registered development cohort. No keys or inferred labels here."""

import argparse
from collections import Counter
from pathlib import Path
from hashlib import sha256
from . import run_joint190 as base
from .run_joint190 import (
    read,
    checked,
    persist,
    digest,
    truth,
    prior,
    prior_run,
    validate,
    layout_for,
    complete,
    assertions,
    freeze,
    DATA,
    load_pool,
    load_cache,
    LAW_PIN,
    Authorities,
)
from .prepare_doctrine194 import PIN, private
from law_rag.reasoning.exam_asof import versions
from law_rag.reasoning.doctrine_expansion import Expansion
from law_rag.reasoning.doctrine_lineage import Timeline, revision_notes
from law_rag.reasoning.exam_guard_proof import merge

LOCK = DATA / "exam_doctrine194_lock.json"
NOTES_PIN = "12648494f718b64b02ce770bee3509a79a4863919c59c8fa3d889a47b3e20d34"
STAGES = (190, 191, 192, 193, 194)


def code():
    root = Path(__file__).resolve().parents[1]
    files = list((root / "law_rag/reasoning").glob("doctrine_*.py")) + list(
        (root / "tools").glob("*doctrine194.py")
    )
    files.extend((root / "law_rag/reasoning").glob("*_choices.py"))
    return digest([base.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def evaluate(batch, old, rules, legacy, engine):
    if validate(batch) != engine.time.day or any(
        x["batch"] != digest(batch) or x["year"] != batch["year"] for x in (old, rules, legacy)
    ):
        raise ValueError("different batch")
    records = {str(s): [] for s in STAGES}
    counts = Counter()
    audit = []
    stream = iter(assertions(batch))
    for row, orig, prev, initial in zip(
        batch["rows"], old["records"]["190"], rules["records"], legacy["records"], strict=True
    ):
        layout = layout_for(row)
        vectors = {str(s): [] for s in STAGES}
        for label, c, a in zip(layout.labels, orig["checks"], prev["audit"], strict=True):
            tag, data = next(stream)
            text = data["claim"]
            if (
                c["label"] != label
                or tag != c["claim"]
                or tag != a["claim_id"]
                or digest(text) != a["text_hash"]
            ):
                raise ValueError("claim mismatch")
            paths = [[] for _ in STAGES[1:]]
            if truth(c) is not None:
                counts["retained"] += 1
            elif c.get("review") or a["blocked"] or a["proposal"] or c["state"] == "CONFLICT":
                counts["held"] += 1
            else:
                paths, report = engine.propose(text, [h["id"] for h in a["candidates"]])
                audit.append(dict(report, claim=tag))
                counts["searched"] += 1
                counts["topic_hits"] += bool(report["topics"]["nodes"])
                counts["expanded"] += len(report["sources"][-1]) > len(report["sources"][0])
                counts["candidates"] += len(report["sources"][-1])
                counts["rejected"] += len(report["rejected"])
                for path in paths[-1]:
                    counts[path["method"]] += 1
            for stage, additional in zip(STAGES, [[], *paths], strict=True):
                vectors[str(stage)].append(merge(c, additional))
        for stage, checks in vectors.items():
            answer = complete(layout, checks, initial["relative"])
            if stage == "190" and answer != orig["answer"]:
                raise ValueError("baseline answer drift")
            if answer is not None and any(truth(c) is None for c in checks):
                raise ValueError("partial proof")
            records[stage].append(dict(answer=answer, checks=checks))
    if next(stream, None) is not None:
        raise ValueError("missing check")
    return dict(
        year=batch["year"],
        batch=digest(batch),
        baseline=digest(old),
        records=records,
        audit=audit,
        registry=engine.registry,
        diagnostics=dict(
            engine.stats,
            search=counts,
            rules=len(engine.registry),
            commentary=engine.topics.book.stats(),
        ),
    )


def replay(folder, pool_dir, previous, rules, out, proofs=None):
    private(out)
    baseline = read(base.LOCK)
    if read(previous / "lock190") != baseline or baseline["code"] != base.code():
        raise ValueError("unregistered 190")
    docs = checked(out / "court", PIN)
    pool = load_pool(pool_dir)
    laws = load_cache(folder / "laws", LAW_PIN)
    history = versions(folder)
    notes = revision_notes(
        (folder / "editions/l199774.html").read_text(encoding="utf8"), laws["l199774"]
    )
    if digest(notes) != NOTES_PIN:
        raise ValueError("unexpected amendment notes")
    predictions = {}
    for y in prior.YEARS:
        legacy = read((proofs or previous) / f"experiment{y%100}")
        if freeze(legacy) != read(DATA / f"exam_proof175_lock_{y}.json"):
            raise ValueError("changed 175")
        old = checked(previous / f"joint{y}", baseline["predictions"][str(y)])
        audit = checked(rules / f"rules{y}", read(prior_run.LOCK)["predictions"][str(y)])
        batch = read(pool_dir / str(y))
        day = validate(batch)
        timeline = Timeline(docs, day, history, pool["warnings"], notes)
        result = evaluate(
            batch, old, audit, legacy, Expansion(timeline, Authorities(day, laws, {}, {}, {}))
        )
        persist(out / f"expanded{y}", result)
        predictions[str(y)] = digest(result)
        print(y, result["diagnostics"]["search"], flush=True)
    lock = dict(
        version=194,
        role="development",
        code=code(),
        court=PIN,
        revisions=digest(notes),
        history=digest(history),
        previous=digest(baseline),
        predictions=predictions,
    )
    persist(out / "lock194", lock)
    return lock


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool_dir", "previous", "rules", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--proofs", type=Path)
    replay(**vars(p.parse_args()))
