"""Diagnose uncovered questions without loading labels or persisting exam text."""

import argparse
from collections import Counter
import json
from pathlib import Path
from tools.live_exam import inputs, digest, save
from tools.compare_exam import index


def audit(batch, ground):
    inputs(batch)
    if batch["year"] != int(ground.cutoff[:4]):
        raise ValueError("cutoff mismatch")
    rows = [ground.diagnose(row) for row in batch["rows"]]
    missing = [i for i, r in enumerate(rows, 1) if not r["hits"]]
    options = [o for r in rows for o in r["options"]]
    return dict(
        batch=digest(batch),
        date=ground.cutoff,
        questions=len(rows),
        retrieved=len(rows) - len(missing),
        missing=missing,
        option_status=dict(Counter(o["status"] for o in options)),
        miss_reasons=dict(
            Counter(k for o in options if o["status"] == "miss" for k in o["rejected"])
        ),
        records=rows,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("batch", "bank", "cases", "supplement", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("--expansion", type=Path, help="Use stage 92 cache with proposition retrieval")
    p.add_argument("--date", required=True)
    a = p.parse_args()
    save(
        a.output,
        audit(
            json.loads(a.batch.read_text()),
            index(a.bank, a.cases, a.supplement, a.date, a.expansion),
        ),
    )
