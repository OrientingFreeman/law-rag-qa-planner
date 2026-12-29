"""Generate isolated unit requests and freeze the original and literal baselines."""

import argparse
import json
from pathlib import Path

from law_rag.reasoning.exam_authorities import AuthorityIndex
from law_rag.reasoning.exam_evaluation import digest
from law_rag.reasoning.exam_precedents import PrecedentIndex
from law_rag.reasoning.exam_precedent_sources import load_cases
from law_rag.reasoning.exam_sources import load
from law_rag.reasoning.exam_transfer import TransferIndex
from tools.transfer_exam import units, check
from tools.evaluate_choices import probe


def save(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, ensure_ascii=False, sort_keys=True)
    print(path.name, digest(obj))


def prepare(batch, docs, cases, extra, day):
    year = batch["year"]
    if int(day[:4]) != year:
        raise ValueError("date mismatch")
    index = TransferIndex(docs | cases | extra, day)
    answers = []
    original = probe(
        batch["rows"],
        year,
        raw_paper=True,
        bank=AuthorityIndex(docs, year),
        precedents=PrecedentIndex(cases, year),
        authority_trace=True,
        apply_cases=True,
        reviewed_rules=True,
        supplement=extra,
        on_frozen=answers.extend,
    )
    trace = iter(original["authority_trace"])
    requests = {}
    groups = []
    for n, row in enumerate(batch["rows"], 1):
        items = []
        for body in units(row):
            request, proof = index.request(row[0], body)
            record = next(trace)
            if not record["unit"].startswith(f"probe-{n}:"):
                raise ValueError("unit misalignment")
            uid = request["id"]
            requests[uid] = request
            items.append(dict(id=uid, prior=record.get("truth"), literal=proof))
        groups.append(dict(items=items, prior=dict(answers).get(n)))
    if (
        next(trace, None) is not None
        or sum(i["prior"] is not None for g in groups for i in g["items"]) != original["proposed"]
    ):
        raise ValueError("incomplete baseline")
    return dict(batch=digest(batch), index=index.version, groups=groups), [
        requests[k] for k in sorted(requests)
    ]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("paper", "bank", "cases", "supplement", "plan", "requests"):
        p.add_argument(arg, type=Path)
    p.add_argument("--date", default="2024-07-13")
    p.add_argument(
        "--custom", action="store_true", help="unscored year/rows JSON for a different exam"
    )
    a = p.parse_args()
    batch = json.loads(a.paper.read_text())
    if not a.custom:
        check(batch)
    plan, requests = prepare(
        batch, load(a.bank), load_cases(a.cases), load_cases(a.supplement, supplement=True), a.date
    )
    save(a.plan, plan)
    save(a.requests, requests)
