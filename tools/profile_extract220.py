"""Report isolated role extraction costs. Exclude loading, replay and scoring from inference."""

import argparse
import resource
import time
import json
from pathlib import Path
from .prepare_extract220 import tasks, read
from .propose_extract220 import VARIANTS
from law_rag.reasoning.extract_local import deterministic


def profile(lines, name, kinds):
    timing = []
    loaded = []
    peak = []
    for line in lines:
        fields = line.split()
        if not fields:
            continue
        if fields[0] == "loaded" and fields[1] == name:
            loaded.append(float(fields[2]))
        elif fields[0] == "peak_kib":
            peak.append(int(fields[1]))
        elif fields[0] == "timing":
            _, i, kind, tokens, seconds = fields
            if int(i) != len(timing) + 1 or kind != kinds[len(timing)]:
                raise ValueError("partial or unordered run")
            timing.append((int(tokens), float(seconds)))
    if len(timing) != len(kinds) or len(loaded) != 1 or len(peak) != 1:
        raise ValueError("incomplete timing log")
    return dict(
        inputs=len(kinds),
        tokens_evaluated=sum(n for n, t in timing),
        load_seconds=loaded[0],
        inference_seconds=round(sum(t for n, t in timing), 3),
        peak_kib=peak[0],
    )


def measure(out, logs):
    queue = tasks(read(out / "plan"))
    start = time.monotonic()
    for kind, text in queue.values():
        deterministic(text, kind)
    base = dict(
        inputs=len(queue),
        inference_seconds=round(time.monotonic() - start, 6),
        peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    result = {"heuristic": base}
    for name, path in zip(VARIANTS, logs, strict=True):
        result[name] = profile(path.read_text().splitlines(), name, [k for k, t in queue.values()])
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("logs", type=Path, nargs=2, help="2b then 9b stdout logs")
    args = p.parse_args()
    print(json.dumps(measure(**vars(args)), indent=2))
