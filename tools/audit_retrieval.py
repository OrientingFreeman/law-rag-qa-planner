"""Diagnose uncovered questions without loading labels or persisting exam text."""

import argparse
from collections import Counter
import json
from pathlib import Path
from tools.live_exam import inputs, digest, save
from tools.compare_exam import index
from tools.review_live import Grounding
from law_rag.reasoning.exam_retrieval import ConceptGrounding
from law_rag.reasoning.exam_precedent_sources import case_specs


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
        shared_only=sum(
            bool(r["hits"]) and all(h.get("scope") == "shared" for h in r["hits"]) for r in rows
        ),
        missing=missing,
        option_status=dict(Counter(o["status"] for o in options)),
        miss_reasons=dict(
            Counter(k for o in options if o["status"] == "miss" for k in o["rejected"])
        ),
        records=rows,
    )


def compare_stages(batch, bank, cases, supplement, day, expansion):
    if not expansion:
        raise ValueError("stage comparison needs --expansion")
    new = index(bank, cases, supplement, day, expansion)
    added = case_specs(expansion=True)
    result = {}
    for name, ground in (
        ("original", index(bank, cases, supplement, day)),
        ("expanded", Grounding(new.engine)),
        ("concept", ConceptGrounding(new.engine)),
        ("composite", new),
    ):
        data = audit(batch, ground)
        data["expansion_hits"] = sum(
            any(ground.sources[h["id"]].source in added for h in record["hits"])
            for record in data.pop("records")
        )
        result[name] = data
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("batch", "bank", "cases", "supplement", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("--expansion", type=Path, help="Use stage 92 cache with proposition retrieval")
    p.add_argument("--date", required=True)
    p.add_argument(
        "--stages",
        action="store_true",
        help="Compare original, expanded, concept and composite retrieval",
    )
    a = p.parse_args()
    batch = json.loads(a.batch.read_text())
    args = (a.bank, a.cases, a.supplement, a.date, a.expansion)
    save(a.output, compare_stages(batch, *args) if a.stages else audit(batch, index(*args)))
