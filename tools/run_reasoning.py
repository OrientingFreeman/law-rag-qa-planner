"""Prepare a local ranking, collect model scores or reconstruct and lock all choices."""

from pathlib import Path
import argparse
import json
from math import isfinite
from law_rag.reasoning.exam_router import Router, COMPOSITE
from law_rag.reasoning.exam_decisions import layout_for, binary_subject
from law_rag.reasoning.exam_live import SHA256, RUNTIME, LocalModel, digest
from law_rag.reasoning.exam_editions import build
from tools.prepare_reasoning import validate, DATA
from tools.reasoning_pairs import query
from tools.hybrid_exam import (
    HybridIndex,
    MiniLM,
    HybridGrounding,
    PairModel,
    diagnostics,
    tokenizer,
    AuditInputs,
    Checkpoints,
)
from tools.compare_exam import plan
from tools.run_transfer import save

CONTROL = dict(weights=SHA256, runtime=RUNTIME, threads=8)


def read(path):
    return json.loads(path.read_text())


def ranking(engine, batch, weights, folder):
    idx = HybridIndex(engine, MiniLM(folder / "mini"), folder / f"vectors{batch['year']%100}.npz")
    tok = tokenizer(weights)
    g = HybridGrounding(
        engine,
        idx,
        PairModel(folder / "rerank"),
        lambda t: len(tok.tokenize(t.encode(), add_bos=False, special=True)),
    )
    report = diagnostics(batch, g)
    if batch["year"] == 2020 and digest(report) != read(DATA / "exam_hybrid_metrics.json")["audit"]:
        raise ValueError("stage 104 retrieval changed")
    return report


def prompts(batch, engine, report):
    g = AuditInputs(batch, engine, report)
    for row, (_, text, hits), record in zip(
        batch["rows"], plan(batch, g), report["records"], strict=True
    ):
        layout = layout_for(row)
        texts = [text]
        if layout.kind in COMPOSITE:
            included = {h["id"] for h in hits}
            for claim, opt in zip(layout.claims, record["options"], strict=True):
                k = opt["candidate"]
                source = ""
                if k is not None:
                    if k not in included:
                        raise ValueError("unattached authority")
                    u = engine.sources[k]
                    source = f"[{u.ref}] {u.text}"
                texts.append(query(binary_subject(row[0], claim), engine.day, source))
        yield texts


def infer(model, batch, engine, report):
    data = []
    for n, texts in enumerate(prompts(batch, engine, report), 1):
        data.append([model.infer(t) for t in texts])
        print(n, len(texts), flush=True)
    return dict(control=CONTROL, batch=digest(batch), audit=digest(report), raw=data)


def replay(batch, engine, report, run, calibration):
    if run["control"] != CONTROL or run["batch"] != digest(batch) or run["audit"] != digest(report):
        raise ValueError("changed run inputs")
    router = Router(engine, calibration["fit"])
    records = []
    for row, texts, info, raw in zip(
        batch["rows"], prompts(batch, engine, report), report["records"], run["raw"], strict=True
    ):
        for t, r in zip(texts, raw, strict=True):
            if (
                r["prompt"] != digest(t)
                or type(r["tokens"]) != int
                or not 0 < r["tokens"] < 3072
                or len(r["logits"]) != 4
                or not all(type(x) in (float, int) and isfinite(x) for x in r["logits"])
            ):
                raise ValueError("invalid model response")
        if raw[0]["tokens"] != info["used_tokens"]:
            raise ValueError("changed input length")
        deltas = [r["logits"][0] - r["logits"][1] for r in raw[1:]]
        records.append(router.analyse(row, info, raw[0]["logits"], deltas))
    return dict(
        batch=digest(batch),
        audit=digest(report),
        raw=digest(run),
        day=engine.day,
        calibration=digest(calibration),
        control=CONTROL,
        records=records,
    )


def lock(result):
    return {k: v for k, v in result.items() if k != "records"} | dict(
        result=digest(result),
        questions=len(result["records"]),
        predictions={
            k: digest([r[k] for r in result["records"]])
            for k in ("base", "baseline_model", "choice")
        },
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("rank", "infer", "replay"))
    p.add_argument("folder", type=Path)
    p.add_argument("year", type=int, choices=(2019, 2020))
    p.add_argument("--output", type=Path)
    a = p.parse_args()
    d = a.folder
    from law_rag.reasoning.exam_live import WEIGHTS

    batch = read(d / "batches" / str(a.year))
    day = validate(batch)
    weights = d / WEIGHTS
    engine = build(*(d / k for k in ("bank", "cases", "supplement", "extra", "new", "laws")), day)
    short = str(a.year % 100)
    audit = d / ("audit" + short)
    raw = d / ("raw" + short)
    if a.mode == "rank":
        save(a.output or audit, ranking(engine, batch, weights, d))
        return
    report = read(audit)
    if a.mode == "infer":
        model = Checkpoints(LocalModel(weights, 8), d / "ck", CONTROL)
        save(a.output or raw, infer(model, batch, engine, report))
        return
    result = replay(batch, engine, report, read(raw), read(d / "calibration"))
    save(a.output or d / ("reasoning" + short), result)
    if not a.output:
        save(d / ("lock" + short), lock(result))


if __name__ == "__main__":
    main()
