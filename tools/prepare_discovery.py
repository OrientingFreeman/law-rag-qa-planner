"""Create a local cache from pinned, independently downloaded public authority files."""

import argparse
from pathlib import Path
from urllib.request import urlopen
from tempfile import NamedTemporaryFile
from hashlib import sha256
from http.client import IncompleteRead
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
from law_rag.reasoning.exam_sources import MAX_BYTES, ROOT, source_url
from law_rag.reasoning.exam_provisions import extract


def fetch(urls, path, *, checksum=None, edition=None):
    """Publish only a verified response. Existing local inputs stay untouched."""
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    for url in urls:
        try:
            with NamedTemporaryFile(dir=path.parent, delete=False) as f:
                tmp = Path(f.name)
                try:
                    h = sha256()
                    with urlopen(url, timeout=150) as src:
                        for chunk in iter(lambda: src.read(1024**2), b""):
                            if edition and f.tell() + len(chunk) > MAX_BYTES:
                                raise ValueError("oversized edition")
                            f.write(chunk)
                            h.update(chunk)
                    f.close()
                    if edition:
                        law, key, day = edition
                        actual, provisions = extract(tmp.read_bytes(), key, law)
                        if actual != day or not provisions:
                            raise ValueError("wrong edition")
                    elif h.hexdigest() != checksum:
                        raise ValueError("wrong case shard")
                    tmp.replace(path)
                    return
                finally:
                    tmp.unlink(missing_ok=True)
        except (OSError, IncompleteRead, ValueError, KeyError) as exc:
            failure = exc
    raise ValueError(f"could not verify {path.name}") from failure


def prepare(folder, output, download):
    if output.exists():
        return load_cache(output, CASE_PIN)
    if download:
        for name, checksum in FILES.items():
            url = f"https://huggingface.co/datasets/{DATASET}/resolve/{REV}/data/{name}"
            fetch([url] * 3, folder / name, checksum=checksum)
    data = collect(rows(folder))
    if fingerprint(data) != CASE_PIN:
        raise ValueError("extracted case set changed")
    save(output, data)
    return data


def prepare_laws(folder, output, download):
    if output.exists():
        return load_cache(output, LAW_PIN)
    if download:
        for law, versions in EDITIONS.items():
            for key, day in versions.items():
                base = ROOT + "lsInfoR.do?lsiSeq=" + key[1:]
                fetch(
                    [source_url(key, day, True), base + "&viewCls=lsInfoP", base],
                    folder / (key + ".html"),
                    edition=(law, key, day),
                )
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
