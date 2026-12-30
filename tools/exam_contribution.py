"""Paired, answer-free experiment. Only the separate scorer may open an answer key."""

from pathlib import Path
import argparse
from law_rag.reasoning.exam_live import WEIGHTS, LocalModel, digest
from law_rag.reasoning.exam_router import best, route
from law_rag.reasoning.exam_proof_run import RuleRun
from law_rag.reasoning.exam_relevance import screen
from law_rag.reasoning.exam_decisions import layout_for
from tools.hybrid_exam import tokenizer, AuditInputs
from tools.run_reasoning import infer
from tools.live_exam import run
from tools.live_results import validate as direct_scores
from tools.run_reasoning import CONTROL, Checkpoints, DATA, build, read, replay, save, validate

ARMS = ("direct", "rag", "rules", "integrated", "stage115", "screened_rag", "screened_115")
CALIBRATION = DATA / "exam_reasoning_calibration.json"


def paper(folder, year):
    batch = read(folder / "batches" / str(year))
    day = validate(batch)
    if batch["year"] != year:
        raise ValueError("wrong paper")
    return batch, day


def corpus(folder, day):
    return build(
        *(folder / k for k in ("bank", "cases", "supplement", "extra", "new", "laws")), day
    )


def backend(folder):
    return Checkpoints(LocalModel(folder / WEIGHTS, CONTROL["threads"]), folder / "ck", CONTROL)


def controls(batch, engine, audit, direct, raw):
    year = batch["year"]
    registered = read(DATA / f"exam_reasoning_lock_{year}.json")
    calibration = read(CALIBRATION)
    if (
        engine.day != validate(batch)
        or digest(audit) != registered["audit"]
        or digest(calibration) != registered["calibration"]
        or direct["threads"] != CONTROL["threads"]
    ):
        raise ValueError("unregistered control")
    plain = direct_scores(batch, direct)
    prior = replay(batch, engine, audit, raw, calibration)
    return [
        dict(direct=best(a), rag=b["baseline_model"], stage115=b["choice"])
        for a, b in zip(plain, prior["records"], strict=True)
    ]


def freeze(report):
    records = report["records"]
    if not records:
        raise ValueError("empty run")
    return {k: v for k, v in report.items() if k != "records"} | dict(
        result=digest(report),
        questions=len(records),
        predictions={name: digest([r["arms"][name] for r in records]) for name in ARMS},
    )


def revised_audit(batch, engine, audit, tok):
    expected = read(DATA / f"exam_reasoning_lock_{batch['year']}.json")
    if digest(audit) != expected["audit"] or validate(batch) != engine.day:
        raise ValueError("changed retrieval")
    AuditInputs(batch, engine, audit)

    def count(t):
        return len(tok.tokenize(t.encode(), add_bos=False, special=True))

    return dict(
        batch=digest(batch),
        date=engine.day,
        original=digest(audit),
        records=[
            screen(row, r, engine, count)
            for row, r in zip(batch["rows"], audit["records"], strict=True)
        ],
    )


def independent(batch, engine, screened):
    if engine.day != validate(batch):
        raise ValueError("cutoff mismatch")
    AuditInputs(batch, engine, screened)
    run = RuleRun(engine)
    return [
        run.analyse(row, info) for row, info in zip(batch["rows"], screened["records"], strict=True)
    ]


def combine(batch, engine, audit, direct, raw, screened, updated, proofs):
    arms = controls(batch, engine, audit, direct, raw)
    if digest(proofs) != digest(independent(batch, engine, screened)):
        raise ValueError("independent proof mismatch")
    cal = read(CALIBRATION)
    # Reconstruct every prompt, including standalone propositions, before reading any vote.
    checked = replay(batch, engine, screened, updated, cal)
    records = []
    for row, control, record, raw_row, prior in zip(
        batch["rows"], arms, proofs, updated["raw"], checked["records"], strict=True
    ):
        deltas = [r["logits"][0] - r["logits"][1] for r in raw_row[1:]]
        decision = route(
            layout_for(row),
            record["checks"],
            raw_row[0]["logits"],
            deltas,
            cal["fit"],
            record["relative"],
        )
        if decision["limits"] != record["limits"]:
            raise ValueError("different rule constraints")
        votes = dict(
            control,
            screened_rag=prior["baseline_model"],
            screened_115=prior["choice"],
            rules=record["choice"],
            integrated=decision["choice"],
        )
        records.append(dict(record, arms=votes, decision=decision))
    return dict(
        year=batch["year"],
        day=engine.day,
        batch=digest(batch),
        control=CONTROL,
        calibration=digest(cal),
        audit=digest(audit),
        direct=digest(direct),
        raw=digest(raw),
        screened=digest(screened),
        updated=digest(updated),
        proofs=digest(proofs),
        records=records,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("direct", "screen", "rules", "infer", "replay"))
    p.add_argument("folder", type=Path)
    p.add_argument("year", choices=(2019, 2020), type=int)
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    d = a.folder
    batch, day = paper(d, a.year)
    short = str(a.year % 100)

    def source(prefix):
        return read(d / (prefix + short))

    def emit(prefix, data):
        save(a.output or d / (prefix + short), data)

    if a.mode == "direct":
        emit("direct", run(batch, backend(d), CONTROL["threads"]))
        return
    engine = corpus(d, day)
    audit = source("audit")
    if a.mode == "screen":
        emit("screen", revised_audit(batch, engine, audit, tokenizer(d / WEIGHTS)))
        return
    screened = source("screen")
    if a.mode == "rules":
        emit("proof", independent(batch, engine, screened))
        return
    if a.mode == "infer":
        emit("updated", infer(backend(d), batch, engine, screened))
        return
    if screened != revised_audit(batch, engine, audit, tokenizer(d / WEIGHTS)):
        raise ValueError("changed filtered candidates")
    report = combine(
        batch,
        engine,
        audit,
        source("direct"),
        source("raw"),
        screened,
        source("updated"),
        source("proof"),
    )
    emit("experiment", report)
    if not a.output:
        save(d / ("freeze" + short), freeze(report))


if __name__ == "__main__":
    main()
