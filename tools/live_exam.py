"""Run a full answer-free batch on local weights. Always write to a new file."""

import argparse
import json
from pathlib import Path

from law_rag.reasoning.exam_live import LocalModel, SHA256, RUNTIME, digest, prompt
from tools.run_transfer import save


def inputs(batch):
    if set(batch) != {"year", "rows", "overlaps"} or type(batch["year"]) != int:
        raise ValueError("plain exam batch required")
    rows = batch["rows"]
    if not isinstance(rows, list) or not rows or any(not isinstance(r, list) for r in rows):
        raise ValueError("invalid rows")
    excluded = batch["overlaps"]
    if (
        not isinstance(excluded, list)
        or any(type(i) is not int or not 1 <= i <= len(rows) for i in excluded)
        or sorted(set(excluded)) != excluded
    ):
        raise ValueError("invalid or repeated overlap indices")
    return [prompt(r) for r in rows]


def run(batch, model, threads):
    texts = inputs(batch)
    records = []
    for i, text in enumerate(texts, 1):
        result = model.infer(text)
        if result["prompt"] != digest(text):
            raise ValueError("prompt mismatch")
        records.append(result)
        print(f"{i}/{len(texts)} ({result['tokens']} tokens)", flush=True)
    return dict(
        batch=digest(batch), weights=SHA256, runtime=RUNTIME, threads=threads, records=records
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("batch", "weights", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--threads", type=int, default=8)
    a = p.parse_args()
    if a.output.exists():
        raise FileExistsError(a.output)
    batch = json.loads(a.batch.read_text())
    inputs(batch)
    save(a.output, run(batch, LocalModel(a.weights, a.threads), a.threads))


if __name__ == "__main__":
    main()
