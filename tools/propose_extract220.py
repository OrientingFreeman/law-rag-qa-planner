"""One CPU model per process. Keep per-input scores outside the repository."""

import argparse, resource, time
from pathlib import Path
from .prepare_extract220 import tasks, digest, read, persist, private
from law_rag.reasoning.extract_local import VARIANTS, THREADS, RUNTIME, MODELS, Extractor, unpack


def config(name):
    return dict(weights=MODELS[name].SHA256, threads=THREADS, runtime=RUNTIME)


def propose(folder, out, name):
    private(out)
    plan = read(out / "plan")
    queue = tasks(plan)
    directory = out / name
    private(directory)
    start = time.monotonic()
    model = Extractor(folder, name)
    load = time.monotonic() - start
    print("loaded", name, round(load, 3), flush=True)
    for i, (key, (kind, text)) in enumerate(queue.items()):
        dest = directory / key
        if dest.exists():
            packet = read(dest)
            if packet["config"] != config(name):
                raise ValueError("unexpected model")
            unpack(text, kind, packet["raw"])
            continue
        tick = time.monotonic()
        raw = model.infer(text)
        elapsed = time.monotonic() - tick
        unpack(text, kind, raw)
        persist(dest, dict(config=config(name), raw=raw))
        print("timing", i + 1, kind, raw["tokens"], round(elapsed, 3), flush=True)
    print("peak_kib", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("name", choices=VARIANTS)
    propose(**vars(p.parse_args()))
