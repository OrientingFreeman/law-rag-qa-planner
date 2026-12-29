"""Run a paired experiment without the answer sheet. Do not persist prompts or completions."""

import argparse
import json
from pathlib import Path
from time import perf_counter_ns
from law_rag.reasoning.exam_variants import MODELS, Local
from law_rag.reasoning.exam_remote import Hosted
from tools.live_exam import inputs, digest, save
from tools.review_live import index as baseline, corpus
from law_rag.reasoning.exam_composite import CompositeGrounding


def index(bank, cases, supplement, day, expansion=None):
    if expansion is None:
        return baseline(bank, cases, supplement, day)
    return CompositeGrounding(corpus(bank, cases, supplement, day, expansion))


def plan(batch, ground):
    if batch["year"] != int(ground.cutoff[:4]):
        raise ValueError("cutoff year mismatch")
    items = []
    for row, plain in zip(batch["rows"], inputs(batch), strict=True):
        hits = ground.search(row)
        enriched = ground.render(row, hits) if hits else plain
        items.append((plain, enriched, hits))
    return items


def experiment(batch, ground, backend):
    items = plan(batch, ground)
    records = []
    for i, (plain, enriched, hits) in enumerate(items, 1):
        entry = dict(evidence=hits)
        for name, text in (("direct", plain), ("rag", enriched)):
            if name == "rag" and not hits:
                entry[name] = entry["direct"].copy()
                continue
            start = perf_counter_ns()
            result = backend.answer(text)
            elapsed = perf_counter_ns() - start
            entry[name] = dict(result, prompt=digest(text), elapsed_ns=elapsed)
        records.append(entry)
        print(f"{i}/{len(items)}", flush=True)
    return dict(
        batch=digest(batch),
        date=ground.cutoff,
        config=backend.config,
        records=records,
        plan=digest([(a, b, h) for a, b, h in items]),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("batch", "bank", "cases", "supplement", "output"):
        p.add_argument(arg, type=Path)
    p.add_argument("--expansion", type=Path, help="Use stage 92 cache with proposition retrieval")
    p.add_argument("--date", required=True)
    p.add_argument("--provider", choices=("local", "openai", "gemini"), default="local")
    p.add_argument("--model", required=True)
    p.add_argument(
        "--allow-remote",
        action="store_true",
        help="Send exam text and retrieved passages to selected paid API",
    )
    p.add_argument("--max-output", type=int, default=512)
    p.add_argument("--timeout", type=float, default=90)
    p.add_argument("--directory", type=Path)
    p.add_argument("--threads", type=int, default=8)
    p.add_argument("--think-tokens", type=int, default=0)
    p.add_argument("--steps", action="store_true", help="Add staged legal analysis instructions")
    a = p.parse_args()
    if a.output.exists():
        raise FileExistsError(a.output)
    batch = json.loads(a.batch.read_text())
    inputs(batch)
    if a.provider == "local":
        if not a.directory or a.model not in MODELS:
            p.error("local inference needs --directory and --model from " + ", ".join(MODELS))
        backend = Local(a.directory, a.model, a.threads, a.think_tokens, a.steps)
    else:
        if a.think_tokens:
            p.error("--think-tokens is for local Qwen only")
        backend = Hosted(
            a.provider,
            a.model,
            enabled=a.allow_remote,
            steps=a.steps,
            max_output=a.max_output,
            timeout=a.timeout,
        )
    ground = index(a.bank, a.cases, a.supplement, a.date, a.expansion)
    save(a.output, experiment(batch, ground, backend))


if __name__ == "__main__":
    main()
