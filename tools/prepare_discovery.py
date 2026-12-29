"""Create a local cache from pinned, independently downloaded public authority files."""

import argparse
from pathlib import Path
from urllib.request import urlopen
from tempfile import NamedTemporaryFile
from shutil import copyfileobj
from law_rag.reasoning.exam_library import (
    DATASET,
    REV,
    FILES,
    collect,
    rows,
    CASE_PIN,
    load_cache,
    fingerprint,
)
from tools.run_transfer import save
from law_rag.reasoning.exam_editions import EDITIONS, LAW_PIN, read_editions
from law_rag.reasoning.exam_sources import source_url


def fetch(url, path):
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            with urlopen(url, timeout=150) as src:
                copyfileobj(src, f)
            f.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def prepare(folder, output, download):
    if output.exists():
        return load_cache(output, CASE_PIN)
    if download:
        for name in FILES:
            fetch(
                f"https://huggingface.co/datasets/{DATASET}/resolve/{REV}/data/{name}",
                folder / name,
            )
    data = collect(rows(folder))
    if fingerprint(data) != CASE_PIN:
        raise ValueError("extracted case set changed")
    save(output, data)
    return data


def prepare_laws(folder, output, download):
    if output.exists():
        return load_cache(output, LAW_PIN)
    if download:
        for versions in EDITIONS.values():
            for key, day in versions.items():
                fetch(source_url(key, day, True), folder / (key + ".html"))
    data = read_editions(folder)
    if fingerprint(data) != LAW_PIN:
        raise ValueError("extracted edition set changed")
    save(output, data)
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--download", action="store_true")
    p.add_argument("--laws", action="store_true")
    a = p.parse_args()
    if a.laws:
        versions = prepare_laws(a.folder, a.output, a.download)
        print(len(versions), "editions")
        raise SystemExit(0)
    data = prepare(a.folder, a.output, a.download)
    print(len(data), "cases", sum(len(v["rows"]) for v in data.values()), "pairs")
