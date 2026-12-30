"""Measure pinned local models without storing generated text or supplying exam labels."""

import argparse, time, resource
from pathlib import Path
from law_rag.reasoning.exam_judge_trials import jobs, NATURAL, digest
from law_rag.reasoning.exam_deliberate import deliberate
from law_rag.reasoning.exam_variants import gemma_chat
from law_rag.reasoning.exam_trial_models import MODELS, included
from law_rag.reasoning.exam_live import LocalModel, RUNTIME
from .run_reasoning import save, read

BUDGET = 16


def natural(model, text, bos):
    tokens = model.tokenize(text.encode(), add_bos=bos, special=True)
    if len(tokens) + 8 >= model.n_ctx():
        raise ValueError("overflow")
    model.reset()
    model._ctx.kv_cache_clear()
    generated = []
    choice = None
    for t in model.generate(tokens, temp=0, reset=False):
        if t == model.token_eos():
            break
        generated.append(t)
        word = model.detokenize(generated).decode(errors="ignore").strip().strip('"* ')
        choice = next((i for i, w in enumerate(NATURAL) if word.startswith(w)), None)
        if choice is not None or len(generated) >= 8:
            break
    return dict(tokens=len(tokens), generated=len(generated), choice=choice)


def collect(folder, out, name, threads):
    out.mkdir(parents=True, exist_ok=True)
    v = MODELS[name]
    config = dict(name=name, weights=v.SHA256, runtime=RUNTIME, threads=threads, budget=BUDGET)
    start = time.monotonic()
    engine = LocalModel(folder / v.WEIGHTS, threads, variant=v)
    load = time.monotonic() - start
    rows = []
    for key, text in jobs():
        if not included(name, key):
            continue
        kind = key[2]
        gemma = name == "gemma3-4b"
        if gemma:
            if kind == "think":
                continue
            text = gemma_chat(text)
        pin = digest([config, key, text])
        path = out / pin
        if path.exists():
            item = read(path)
            if item["pin"] != pin or digest(item["raw"]) != item["checksum"]:
                raise ValueError("invalid cached run")
        else:
            t = time.monotonic()
            if kind == "think":
                raw = deliberate(engine, text, BUDGET)
            elif kind == "natural":
                raw = natural(engine.model, text, gemma)
            else:
                raw = engine.infer(text, bos=gemma)
            item = dict(
                key=key,
                pin=pin,
                raw=raw,
                checksum=digest(raw),
                seconds=round(time.monotonic() - t, 3),
            )
            save(path, item)
        rows.append(item)
        print(name, len(rows), key, item["seconds"], flush=True)
    save(
        out / ("trials-" + name),
        dict(
            config=config,
            load_seconds=round(load, 3),
            rows=rows,
            peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("name", choices=tuple(MODELS))
    p.add_argument("--threads", type=int, default=8)
    a = p.parse_args()
    collect(a.folder, a.out, a.name, a.threads)
