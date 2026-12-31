"""Run one pinned CPU model per process. Keep the plan and logits outside Git."""

import argparse
from pathlib import Path
import resource
import time
from .run_cite310 import core, private, digest, persist
from law_rag.reasoning.propose316_local import Reader, decode, ARMS, MODELS, RUNTIME


def run(folder, out, arm, threads):
    private(out)
    plan = core.read(out / "plan316")
    start = time.monotonic()
    reader = Reader(folder, arm, threads)
    loaded = time.monotonic() - start
    print("loaded", arm, loaded, flush=True)
    records = {}
    times = []
    for k, p in sorted(plan.items()):
        s = time.monotonic()
        packet = reader.infer(p["text"], p["titles"])
        times.append(time.monotonic() - s)
        decode(p["text"], p["titles"], packet)
        records[k] = packet
        print(len(records), packet["tokens"], round(times[-1], 3), flush=True)
        persist(
            out / (arm + ".progress" + str(len(records))),
            dict(plan=digest(plan), records=records),
        )
    persist(
        out / arm,
        dict(
            model=arm,
            weights=MODELS[arm].SHA256,
            runtime=RUNTIME,
            threads=threads,
            plan=digest(plan),
            records=records,
        ),
    )
    persist(
        out / (arm + ".stats"),
        dict(
            load=loaded,
            seconds=times,
            rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("arm", choices=ARMS)
    p.add_argument("--threads", type=int, default=4)
    run(**vars(p.parse_args()))
