"""Build a disjoint private sample, releasing only counts and digests."""

from pathlib import Path
import argparse, json, os
from .collect_readiness import inputs, plan, prior, read, save
from law_rag.reasoning.exam_analogies import SOURCE_FILE, SOURCE_PIN
from law_rag.reasoning.exam_scope_review import registry
from law_rag.reasoning.exam_transfer_probe import run_probe, digest, blind_rows, reviewed


def probe(folder, baseline, blind=False):
    sources = read(SOURCE_FILE)
    if digest(sources) != SOURCE_PIN:
        raise ValueError("changed source registry")
    exclude = {v["docket"] for v in [*registry().values(), *sources.values()]}
    for year in sorted(prior.YEARS):
        b, base, search = inputs(folder, baseline, year)
        units = search.index.asof.engine.sources
        # Exclude the 148 extraction smoke sample as well as queries shown to both earlier models.
        registered = {v["docket"] for v in registry().values()}
        used = set()
        for r in base["records"]:
            for c in r["checks"]:
                registered.update(
                    units[h["id"]].ref
                    for h in c["retrieval"]["hits"]
                    if h["id"] in search.index.units
                )
                used.update(h["key"] for h in c["analysis"]["comparisons"])
        previous = {}
        for k in sorted(search.index.entries, key=digest):
            u = units[k]
            if u.case and u.ref not in registered:
                previous.setdefault(u.ref, k)
            if len(previous) == 100:
                break
        if digest(previous) != base["probe"]["sample"]:
            raise ValueError("different 148 sample")
        exclude.update(previous)
        for file, field in (("audit", "audit"), ("screen", "screened")):
            earlier = read(folder / f"{file}{year%100}")
            if digest(earlier) != base[field]:
                raise ValueError("different model retrieval")
            for r in earlier["records"]:
                used.update(h["id"] for h in r["hits"])
                used.update(h["id"] for o in r["options"] for h in o["ranked"])
        for r in base["records"]:
            for c in r["checks"]:
                used.update(h["id"] for h in c["retrieval"]["hits"])
                used.update(k for p in c["proofs"] for k in p["ids"])
        for row in plan(search, b, base):
            for report, _ in row:
                used.update(h["id"] for h in report["ranking"] + list(report["selected"].values()))
        exclude.update(units[k].ref for k in used if k in units and units[k].case)
    if blind:
        return blind_rows(search, exclude)
    return run_probe(search, exclude)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "baseline", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--export-blind", action="store_true")
    parser.add_argument("--reviews", nargs=2, type=Path)
    a = parser.parse_args()
    if a.export_blind or a.reviews:
        rows = probe(a.folder, a.baseline, True)
        if a.export_blind:
            if any((p / ".git").exists() for p in (a.out.resolve(), *a.out.resolve().parents)):
                raise ValueError("private directory required")
            with os.fdopen(
                os.open(a.out / "blind.json", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
            ) as f:
                json.dump(rows, f, ensure_ascii=False)
            print("blind", len(rows), digest(rows))
        if a.reviews:
            print(reviewed(rows, [read(p) for p in a.reviews]))
        raise SystemExit
    result = probe(a.folder, a.baseline)
    path = a.out / "stress"
    if path.exists():
        if read(path) != result:
            raise ValueError("probe drift")
    else:
        save(path, result)
    print(result)
