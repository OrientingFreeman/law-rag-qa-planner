"""Freeze complete development vectors before using scoring material."""

import argparse
from collections import Counter
from pathlib import Path
from hashlib import sha256
from . import run_reuse250 as base
from .run_reuse250 import (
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

from .pairs_semantics256 import cases
from .probe_semantics256 import matrix, regression
from law_rag.reasoning.passage_query import query
from law_rag.reasoning.semantics256_frame import frame
from law_rag.reasoning.semantics256_review import Reviewer
from law_rag.reasoning import exam_nli_model, exam_structure, exam_modality, exam_semantic

LOCK = DATA / "exam_semantics256_lock.json"
STAGES = ("250", "256")


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        *(root / "law_rag/reasoning").glob("semantics256_*.py"),
        *(root / "tools").glob("*semantics256.py"),
        *(Path(m.__file__) for m in (exam_nli_model, exam_structure, exam_modality, exam_semantic)),
    ]
    return digest([base.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def run(batch, before, book, ranks):
    reviewer = Reviewer(book)
    old = {r["claim"]: r["status"] for r in before["audit"] if r["status"] != "proved"}
    stream = iter(assertions(batch))
    original = before["records"]["250"]
    seeds = []
    current = []
    log = []
    status = Counter()
    counts = Counter()
    for row, prev in zip(batch["rows"], original, strict=True):
        layout = layout_for(row)
        checks = []
        for label, c in zip(layout.labels, prev["checks"], strict=True):
            k, d = next(stream)
            if c["claim"] != k or c["label"] != label or d["day"] != book.day:
                raise ValueError("misaligned claim")
            checks.append(c)
            raw = d["claim"]
            semantic = frame(raw)
            identity = digest(raw)
            if identity in ranks:
                keys = ranks[identity]["bm25"]
                paths, _ = reviewer.case.review(query(raw), keys)
                if paths:
                    seeds.append((raw, keys, paths[0]))
            paths = []
            state = "held"
            if k not in old or base.eligible(c, d, old[k]):
                if not d["context"] and not c.get("review"):
                    paths, state = reviewer.review(raw)
                    if paths:
                        if truth(c) is not None and truth(c) != paths[0]["truth"]:
                            raise ValueError("contradiction with inherited decision")
                        if truth(c) is None:
                            checks[-1] = merge(c, paths)
                            if truth(checks[-1]) is None:
                                raise ValueError("invalid new evidence")
            if truth(c) is None:
                status["proved" if paths else old[k]] += 1
            counts[state] += 1
            log.append(
                dict(claim=k, frame=semantic.verify(raw), state=state, evidence=digest(paths))
            )
        if answer(row, layout, prev["checks"]) != prev["answer"]:
            raise ValueError("changed baseline")
        current.append(dict(answer=answer(row, layout, checks), checks=checks))
    if (
        next(stream, None)
        or len(old) != sum(status.values())
        or len(log) != len({v["claim"] for v in log})
    ):
        raise ValueError("missing assertion")
    tests = regression(reviewer, seeds, before["diagnostics"]["perturbations"])
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records={"250": original, "256": current},
        audit=log,
        diagnostics=dict(status=status, direct=counts, regression=tests),
    )


def replay(folder, pool, court, supplement, prev, out):
    private(out)
    lock = read(base.LOCK)
    if (
        tuple(prior.YEARS) != (2019, 2020)
        or lock != read(prev / "lock250")
        or lock["role"] != "development"
        or lock["code"] != base.code()
        or lock["baseline"] != digest(read(base.base.LOCK))
    ):
        raise ValueError("unregistered 250 baseline")
    docs = checked(court / "court", PIN)
    extra = checked(supplement / "supplement", SUPPLEMENT)
    if docs.keys() & extra.keys():
        raise ValueError("duplicate supplement")
    docs.update(extra)
    laws = load_cache(folder / "laws", LAW_PIN)
    history = checked(folder / "historical", HISTORY)
    history += [v for v in laws.values() if v["law"] == "001671" and v["day"] > history[-1]["day"]]
    warnings = load_pool(pool)["warnings"]
    predictions = {}
    for y in prior.YEARS:
        batch = read(pool / str(y))
        day = validate(batch)
        previous = checked(prev / f"reuse{y}", lock["predictions"][str(y)])
        rank = checked(prev / f"rank{y}", lock["rankings"][str(y)])
        if (
            batch["year"] != y
            or previous["batch"] != digest(batch)
            or previous["year"] != y
            or rank["batch"] != digest(batch)
        ):
            raise ValueError("wrong exam")
        book = Book(Timeline(docs, day, [], warnings), history)
        r = run(batch, previous, book, rank["ranks"])
        predictions[str(y)] = digest(r)
        print(y, r["diagnostics"], flush=True)
        persist(out / f"semantic{y}", r)
        del book
    data = cases(folder)
    model = read(out / "klue")
    results = matrix(data, model)
    persist(out / "matrix", results)
    result = dict(
        version=256,
        role="development",
        baseline=digest(lock),
        code=code(),
        predictions=predictions,
        supplement=SUPPLEMENT,
        pairs=digest(data),
        matrix=digest(results),
        klue=digest(model),
    )
    persist(out / "lock256", result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool", "court", "supplement", "prev", "out"):
        p.add_argument(name, type=Path)
    replay(**vars(p.parse_args()))
