"""Replay every isolated prediction and proof ablation before any key is read."""

import argparse
from hashlib import sha256
from pathlib import Path
from math import isfinite

from .collect_panel import jobs, BINDINGS, NAMES
from .collect_isolation import open_jobs, run, MODELS, RUNTIME
from .run_transfer176 import experiment, prior, digest, read, persist, fingerprint

OPEN = "151da37b4b76d7856936c30fc12306780c1fdc8624d36b3a581273346025ad53"
PANEL = "9b2c886fd8dd2b6bc86837a29ade7ddcfbfa605d2cf3d92b242ef5e67d1f9c6e"


def code():
    root = Path(__file__).resolve().parents[1]
    files = (
        "tools/collect_panel.py",
        "tools/collect_isolation.py",
        "tools/run_transfer176.py",
        "tools/run_isolation177.py",
        "tools/score_isolation177.py",
        "law_rag/reasoning/transfer_audit.py",
        "law_rag/reasoning/evidence_panel.py",
        "law_rag/reasoning/model_isolation.py",
        "tools/run_readiness.py",
        "tools/score_contribution.py",
        "tools/live_results.py",
    )
    return digest([fingerprint(), {f: sha256((root / f).read_bytes()).hexdigest() for f in files}])


def plans(reference, out):
    broad = list(open_jobs(reference))
    panel = list(jobs(reference, read(out / "bindings")))
    if digest(broad) != OPEN or digest(panel) != PANEL:
        raise ValueError("changed isolated treatments")
    lookup = {(j["id"], j["arm"]): j for j in broad}
    if len(lookup) != len(broad) or any(
        j != lookup.get((j["id"], j["arm"])) for j in panel if j["arm"] in ("A", "B")
    ):
        raise ValueError("different panel baseline")
    return {
        name: broad + [j for j in panel if j["arm"] not in ("A", "B")] if name == "9b" else panel
        for name in NAMES
    }


def freeze(transfer, results):
    if tuple(v["year"] for v in transfer["years"]) != prior.YEARS or set(results) != set(NAMES):
        raise ValueError("incomplete run")
    models = {}
    for name, rows in results.items():
        pins = {(r["id"], r["arm"]) for r in rows}
        if len(pins) != len(rows) or len(rows) != (192 if name == "9b" else 48):
            raise ValueError("duplicate or missing prediction")
        if any(not isfinite(r["seconds"]) or r["seconds"] < 0 for r in rows):
            raise ValueError("invalid timings")
        stable = [{k: v for k, v in r.items() if k != "seconds"} for r in rows]
        models[name] = dict(
            count=len(rows),
            weights=MODELS[name].SHA256,
            predictions=digest(stable),
            labels=digest([r["label"] for r in rows]),
        )
    return dict(
        version=177,
        role="development_diagnostics",
        code=code(),
        threads=8,
        runtime=RUNTIME,
        transfer=digest(transfer),
        bindings=BINDINGS,
        open_plan=OPEN,
        panel_plan=PANEL,
        references={str(v["year"]): v["reference"] for v in transfer["years"]},
        models=models,
    )


def replay(folder, reference, out, check=True):
    transfer = experiment(folder, reference)
    persist(out / "transfer", transfer, check)
    results = {
        name: list(run(plan, out / "ck", name)) for name, plan in plans(reference, out).items()
    }
    lock = freeze(transfer, results)
    persist(out / "lock", lock, check)
    return transfer, results, lock


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("freeze", "verify"))
    for k in ("folder", "reference", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    replay(a.folder, a.reference, a.out, a.mode == "verify")
