"""Choose an available calibrated model, optionally running it on a different paper."""

import argparse
import json
import os
from pathlib import Path
from time import perf_counter_ns
from law_rag.reasoning.exam_selection import Limits, select
from law_rag.reasoning.exam_remote import Hosted, ENV
from law_rag.reasoning.exam_variants import MODELS, Local
from law_rag.reasoning.exam_live import RUNTIME
from tools.compare_exam import index, inputs, save, digest


def constraints(p):
    p.add_argument("--max-usd", type=float, help="maximum measured average API USD per question")
    p.add_argument("--max-p95-ms", type=float)
    p.add_argument("--tolerance-points", type=float, default=0.0)
    p.add_argument("--min-coverage", type=float, default=1.0)


def limits(args):
    return Limits(args.max_usd, args.max_p95_ms, args.tolerance_points, args.min_coverage)


def available(config, directory, allow_remote):
    provider = config["provider"]
    if provider == "local":
        variant = MODELS.get(config["model"])
        return bool(
            variant
            and config["weights"] == variant.SHA256
            and config["runtime"] == RUNTIME
            and directory
            and (directory / variant.WEIGHTS).is_file()
        )
    return allow_remote and provider in ENV and bool(os.getenv(ENV[provider], "").strip())


def connect(c, directory, allow_remote):
    if c["provider"] == "local":
        return Local(
            directory, c["model"], c["threads"], c.get("think_tokens", 0), c.get("steps", False)
        )
    return Hosted(
        c["provider"],
        c["model"],
        enabled=allow_remote,
        steps=c["steps"],
        max_output=c["max_output"],
        timeout=c["timeout"],
    )


def apply_choice(batch, choice, backend, ground=None):
    if backend.config != choice["config"]:
        raise ValueError("wrong backend")
    use_rag = choice["mode"] == "rag"
    if use_rag and (ground is None or batch["year"] != int(ground.cutoff[:4])):
        raise ValueError("dated evidence required")
    answers = []
    for row, text in zip(batch["rows"], inputs(batch), strict=True):
        start = perf_counter_ns()
        refs = ground.search(row) if use_rag else []
        if refs:
            text = ground.render(row, refs)
        result = backend.answer(text)
        answers.append(
            dict(
                result,
                prompt=digest(text),
                elapsed_ns=perf_counter_ns() - start,
                evidence=refs,
                review_required=True,
            )
        )
    return dict(batch=digest(batch), selection=choice, answers=answers)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("comparison", type=Path)
    p.add_argument("--directory", type=Path)
    p.add_argument("--allow-remote", action="store_true")
    for name in ("batch", "bank", "cases", "supplement", "output"):
        p.add_argument("--" + name, type=Path)
    p.add_argument("--expansion", type=Path, help="Use stage 92 cache with proposition retrieval")
    p.add_argument("--date")
    constraints(p)
    a = p.parse_args()
    report = json.loads(a.comparison.read_text())
    chosen = select(
        report["results"], limits(a), lambda c: available(c, a.directory, a.allow_remote)
    )
    if chosen is None:
        p.error("no available measured model meets cost, latency and coverage limits")
    print(json.dumps(chosen, indent=2))
    if not a.batch:
        return
    if not a.output or a.output.exists():
        p.error("provide a new output file")
    batch = json.loads(a.batch.read_text())
    inputs(batch)
    if digest(batch) == report["batch"]:
        p.error("use a different paper for deployment")
    ground = None
    if chosen["mode"] == "rag":
        if not all((a.date, a.bank, a.cases, a.supplement)):
            p.error("RAG requires --date, --bank, --cases and --supplement")
        if (report.get("retriever") == "composite") != bool(a.expansion):
            p.error("use the calibrated retrieval mode and matching --expansion")
        ground = index(a.bank, a.cases, a.supplement, a.date, a.expansion)
    backend = connect(chosen["config"], a.directory, a.allow_remote)
    result = apply_choice(batch, chosen, backend, ground)
    save(a.output, dict(result, calibration=digest(report)))


if __name__ == "__main__":
    main()
