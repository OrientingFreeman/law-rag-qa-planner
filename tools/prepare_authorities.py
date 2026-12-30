"""Private, pinned extraction. No exam answers or commentary are part of the catalog."""

from pathlib import Path
import argparse
from .collect_readiness import inputs, prior, digest, save, read
from law_rag.reasoning.exam_opinion_links import original_rows
from law_rag.reasoning.exam_reason_catalog import build


def allowed(search):
    return {
        u.source: [u.ref, u.day]
        for k, u in search.index.units.items()
        if k in search.by_kind["case"]
    }


def prepare(folder, baseline, out):
    out.mkdir(parents=True, exist_ok=True)
    authorities = {}
    for year in prior.YEARS:
        _, _, search = inputs(folder, baseline, year)
        authorities.update(allowed(search))
    result = build(original_rows(folder / "parquet"), authorities)
    path = out / "catalog"
    if path.exists():
        if digest(result) != digest(read(path)):
            raise ValueError("changed catalog")
    else:
        save(path, result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "baseline", "out"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    prepare(a.folder, a.baseline, a.out)
