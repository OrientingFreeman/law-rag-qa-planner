"""Private development-only inference and deterministic replay. Never open a scoring page."""

import argparse
import time
import json
from pathlib import Path
from .run_proof175 import DATA, read, prior, freeze, digest
from law_rag.reasoning.exam_live import LocalModel, RUNTIME
from law_rag.reasoning.model_isolation import (
    NAMES,
    MODELS,
    request,
    ranked_source,
    render,
    interpret,
)


def inputs(folder, year):
    prior.registered(year)
    r = read(folder / f"experiment{year%100}")
    packet = read(folder / f"packet{year%100}")
    lock = read(DATA / f"exam_proof175_lock_{year}.json")
    if r["year"] != year or freeze(r) != lock or digest(packet) != lock["packet"]:
        raise ValueError("unregistered development data")
    pool = {v["id"]: v["input"] for v in packet}
    seen = set()
    for row in r["records"]:
        for log in row["audit"]:
            data = pool[log["id"]]
            if log["id"] in seen or digest([log["claim"], data]) != log["id"]:
                raise ValueError("claim mismatch")
            seen.add(log["id"])
            yield log, data
    if seen != pool.keys() or len(packet) != len(pool):
        raise ValueError("incomplete packet")


def open_jobs(folder):
    for y in prior.YEARS:
        for log, data in inputs(folder, y):
            if log["after"] not in ("UNKNOWN", "CONDITIONAL"):
                continue
            identifier = log["id"]
            key, body = ranked_source(data, log)
            yield request(identifier, "A", data["claim"], data["context"])
            if key:
                yield request(identifier, "B", data["claim"], data["context"], body, [key])


def run(jobs, out, name, folder=None, threads=8):
    if name not in NAMES or type(threads) is not int or not 1 <= threads <= 128:
        raise ValueError("unsupported model configuration")
    model = None
    cfg = dict(name=name, runtime=RUNTIME, threads=threads, weights=MODELS[name].SHA256)
    for i, job in enumerate(jobs, 1):
        text = render(job, name)
        fingerprint = digest([cfg, job, text])
        path = out / fingerprint
        if path.exists():
            record = read(path)
            if record["pin"] != fingerprint or digest(record["raw"]) != record["checksum"]:
                raise ValueError("bad checkpoint")
        else:
            if folder is None:
                raise ValueError("missing inference")
            if model is None:
                v = MODELS[name]
                model = LocalModel(folder / v.WEIGHTS, threads, variant=v)
            start = time.monotonic()
            raw = model.infer(text, bos=name == "gemma3-4b")
            record = dict(
                pin=fingerprint,
                raw=raw,
                checksum=digest(raw),
                seconds=round(time.monotonic() - start, 3),
            )
            interpret(raw, text)
            with path.open("x") as stream:
                json.dump(record, stream, sort_keys=True)
            print(name, i, job["arm"], raw["tokens"], record["seconds"], flush=True)
        label = interpret(record["raw"], text)
        yield dict(
            id=job["id"],
            arm=job["arm"],
            pin=fingerprint,
            label=label,
            seconds=record["seconds"],
            tokens=record["raw"]["tokens"],
            checksum=record["checksum"],
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("model", choices=NAMES)
    p.add_argument("weights", type=Path)
    p.add_argument("--threads", type=int, default=8)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    jobs = list(open_jobs(a.reference))
    print("scheduled", len(jobs), digest(jobs), flush=True)
    list(run(jobs, a.out, a.model, a.weights, a.threads))
