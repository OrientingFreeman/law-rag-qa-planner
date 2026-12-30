"""Use a checked summary for each selected development claim. No trial inputs."""

import argparse
from pathlib import Path
from law_rag.reasoning.exam_opinion_links import original_rows
from law_rag.reasoning.evidence_panel import PANELS, bind, treatments
from .collect_isolation import inputs, open_jobs, run, NAMES, digest, prior, read
from .run_proof175 import persist

CATALOG = "3f4c55de49c79f6673aafa2b09253aef77e7ee89c0df42c81f103f175837682a"


def prepare(folder, archive, reference):
    docs = read(archive / "catalog")
    if digest(docs) != CATALOG:
        raise ValueError("unexpected case registry")
    keys = {v.key.split(".")[0] for v in PANELS.values()}
    rows = {}
    for row in original_rows(folder / "parquet"):
        key = "p" + str(row["판례정보일련번호"])
        if key in keys:
            if key in rows:
                raise ValueError("repeated case")
            rows[key] = row
    result = {}
    for year in prior.YEARS:
        for log, data in inputs(reference, year):
            tag = log["id"]
            if tag not in PANELS:
                continue
            p = PANELS[tag]
            u = data["sources"][p.key]
            src = u["source"]
            row = rows[src]
            if (
                log["after"] not in ("UNKNOWN", "CONDITIONAL")
                or row["법원명"] != "대법원"
                or row["사건번호"] != u["ref"]
            ):
                raise ValueError("changed panel cohort")
            result[tag] = bind(p, u, data["asof"], docs[src], row["전문"], row["판결요지"])
    if result.keys() != PANELS.keys():
        raise ValueError("incomplete panel")
    return result


BINDINGS = "dc7f04c639745c150467184e307fbb7f4f30f0b23d169f28fca98add385c4224"


def jobs(reference, proofs):
    if digest(proofs) != BINDINGS:
        raise ValueError("different source bindings")
    paired = {tag: [] for tag in PANELS}
    for job in open_jobs(reference):
        if job["id"] in paired:
            paired[job["id"]].append(job)
    for y in prior.YEARS:
        for log, data in inputs(reference, y):
            tag = log["id"]
            if tag in paired:
                paired[tag].extend(treatments(tag, data, PANELS[tag], proofs[tag]))
    for items in paired.values():
        if [j["arm"] for j in items] != list("ABCDEF"):
            raise ValueError("missing treatment")
        yield from items


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("prepare", *NAMES))
    for k in ("folder", "archive", "reference", "out"):
        p.add_argument(k, type=Path)
    p.add_argument("--weights", type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.action == "prepare":
        proofs = prepare(a.folder, a.archive, a.reference)
        persist(a.out / "bindings", proofs)
        print("bindings", digest(proofs))
    else:
        proofs = read(a.out / "bindings")
        plan = list(jobs(a.reference, proofs))
        print("panel", len(plan), digest(plan))
        (a.out / "ck").mkdir(exist_ok=True)
        list(run(plan, a.out / "ck", a.action, a.weights))
