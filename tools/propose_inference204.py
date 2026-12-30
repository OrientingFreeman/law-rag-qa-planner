"""Reproducible, budgeted Qwen retrieval pilot on answer-free development inputs."""

from pathlib import Path
import argparse
from .run_doctrine194 import prior, read, validate, assertions, persist, digest, private
from law_rag.reasoning.inference_advice import local, options, prompt, advice, VARIANT
from law_rag.reasoning.exam_live import RUNTIME


def sample(folder):
    tasks = {}
    for year in prior.YEARS:
        batch = read(folder / str(year))
        if batch["year"] != year:
            raise ValueError("wrong cohort")
        validate(batch)
        pool = {
            digest(data["claim"]): data["claim"]
            for _, data in assertions(batch)
            if options(data["claim"])
        }
        for key in sorted(pool)[:6]:
            tasks[key] = pool[key]
    return tasks


def packets(folder, out, *, model_dir=None):
    private(out)
    responses = {}
    model = None
    for key, text in sample(folder).items():
        target = out / key
        if model_dir is not None and not target.exists():
            if model is None:
                model = local(model_dir, 1)
            persist(target, model.infer(prompt(text)))
        row = read(target)
        advice(text, row)
        responses[key] = row
    return dict(weights=VARIANT.SHA256, runtime=RUNTIME, threads=1, responses=responses)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool_dir", "out"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    result = packets(a.pool_dir, a.out, model_dir=a.folder)
    print(digest(result))
