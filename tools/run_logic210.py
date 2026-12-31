"""Development-only 205–210 replay. The question selection step sees only completed verdicts."""

from collections import Counter
from pathlib import Path
from hashlib import sha256
import argparse

from . import run_inference204 as base
from .run_inference204 import (
    prior,
    read,
    checked,
    persist,
    digest,
    validate,
    private,
    truth,
    complete,
    assertions,
    layout_for,
    DATA,
    HISTORY,
    Timeline,
    PIN,
    LAW_PIN,
    load_pool,
    load_cache,
)
from law_rag.reasoning.logic_engine import Engine
from law_rag.reasoning.logic_references import Book
from law_rag.reasoning.logic_links import revision_index
from law_rag.reasoning.exam_guard_proof import merge
from law_rag.reasoning.rebuttal_search import dated

NOTE_PIN = "e45a2739ca23bdfd68fef6eb32f3e7403ea11923e72c5f1510961ecd6543e3e5"
STAGES = tuple(range(204, 211))
LOCK = DATA / "exam_logic210_lock.json"


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("logic_*.py"),
        *(root / "tools").glob("*logic210.py"),
    ]
    return digest([base.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def evaluate(batch, previous, engine):
    if previous["year"] != batch["year"] or previous["batch"] != digest(batch):
        raise ValueError("different batch")
    diagnostics = {d["claim"]: d for d in previous["diagnosis"]}
    stream = iter(assertions(batch))
    rows = {str(s): [] for s in STAGES}
    audit = []
    stats = Counter()
    modes = Counter()
    for row, orig in zip(batch["rows"], previous["records"]["204"], strict=True):
        lay = layout_for(row)
        vectors = {s: [] for s in STAGES}
        for label, c in zip(lay.labels, orig["checks"], strict=True):
            tag, d = next(stream)
            if c["label"] != label or tag != c["claim"]:
                raise ValueError("unbound claim")
            paths = {}
            if truth(c) is None:
                report, paths = engine.inspect(d["claim"], d["context"], diagnostics[tag])
                audit.append(report)
                stats["total"] += 1
                stats[report["status"]] += 1
                if report["held"]:
                    stats["held"] += 1
                else:
                    if (
                        c.get("review")
                        or c["proofs"]
                        or c["state"] not in ("UNKNOWN", "CONDITIONAL")
                    ):
                        raise ValueError("unsafe baseline")
                    stats["eligible"] += 1
                    prior_ok = report["status"] == "parsed"
                    stats["legacy"] += int(prior_ok)
                    stats["tree"] += int(bool(report["tree"]))
                    stats["simple"] += int(report["simple"])
                    stats["combined"] += int(bool(report["tree"]) or prior_ok)
                    stats["modal"] += int(report["modal"])
                    if report["tree"]:
                        stats["root_" + report["operator"]] += 1
                    stats["structured"] += int(
                        report["modal"]
                        or report["operator"] in ("if", "only_if", "even_if", "and", "or")
                    )
            cumulative = []
            for s in STAGES:
                cumulative.extend(paths.get(s, ()))
                vectors[s].append(merge(c, cumulative))
            if truth(c) is None and truth(vectors[210][-1]) is not None:
                modes.update(p["method"] for p in cumulative)
        for s, vector in vectors.items():
            answer = complete(lay, vector, lay.kind == "single" and "가장" in row[0])
            if s == 204 and answer != orig["answer"]:
                raise ValueError("changed baseline")
            if answer is not None and any(truth(c) is None for c in vector):
                raise ValueError("partial answer")
            rows[str(s)].append(dict(answer=answer, checks=vector))
    if next(stream, None) or len({r["reference"] for r in audit}) != len(audit):
        raise ValueError("diagnosis mismatch")
    edges = [e for k in engine.book.rows for e in engine.book.edges(k)]
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records=rows,
        audit=audit,
        edges=edges,
        diagnostics=dict(
            counts=stats,
            methods=modes,
            links=Counter(e["kind"] for e in edges),
            statute_scopes=len(engine.authorities),
        ),
    )


def replay(folder, pool_dir, court, previous, out):
    private(out)
    baseline = read(base.LOCK)
    if (
        read(previous / "lock204") != baseline
        or baseline["code"] != base.code()
        or baseline["history"] != HISTORY
    ):
        raise ValueError("unexpected baseline")
    docs = checked(court / "court", PIN)
    history = checked(folder / "historical", HISTORY)
    pool = load_pool(pool_dir)
    laws = load_cache(folder / "laws", LAW_PIN)
    html = (folder / "editions/l199774.html").read_text(encoding="utf8")
    notes = revision_index(html, laws["l199774"])
    if digest(notes) != NOTE_PIN:
        raise ValueError("revision metadata drift")
    predictions = {}
    for y in prior.YEARS:
        batch = read(pool_dir / str(y))
        if batch["year"] != y:
            raise ValueError("year mismatch")
        day = validate(batch)
        before = checked(previous / f"inference{y}", baseline["predictions"][str(y)])
        timeline = Timeline(docs, day, [], pool["warnings"])
        versions = [v for v in history if v["day"] <= day] + [
            v
            for v in laws.values()
            if v["law"] == "001671" and history[-1]["day"] < v["day"] <= day
        ]
        edition = max(
            (v for v in laws.values() if v["law"] == "001671" and v["day"] <= day),
            key=lambda v: v["day"],
        )
        engine = Engine(Book(edition, day), timeline, versions, notes, dated({}, {}, laws, day))
        run = evaluate(batch, before, engine)
        persist(out / f"logic{y}", run)
        predictions[str(y)] = digest(run)
        print(y, run["diagnostics"], flush=True)
    lock = dict(
        version=210,
        role="development",
        baseline=digest(baseline),
        code=code(),
        notes=digest(notes),
        predictions=predictions,
    )
    persist(out / "lock210", lock)
    return lock


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool_dir", "court", "previous", "out"):
        p.add_argument(name, type=Path)
    replay(**vars(p.parse_args()))
