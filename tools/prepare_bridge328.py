"""323. Verify the frozen NLIS edition list. Store original pages outside Git."""

import argparse
import json
from pathlib import Path
from urllib.request import urlopen
from .run_syntax322 import DATA, private, digest
from law_rag.reasoning.bridge328_history import decode
from law_rag.reasoning.exam_sources import ROOT, source_url, MAX_BYTES

PINS = DATA / "exam_bridge328_editions.json"
PIN = "4093b32f9f3b327a058e918de2abd836aad6fa1965fe967252a7b0c173060194"


def checked(raw, spec):
    law, n, day, stamp = spec
    version, record = decode(raw, law, n, day)
    if digest(record) != stamp:
        raise ValueError("unrecognized law or addendum content")
    return version, record


def load(directory, download=False):
    specs = json.loads(PINS.read_text("utf8"))
    if digest(specs) != PIN:
        raise ValueError("changed edition list")
    if download:
        private(directory)
    versions = []
    records = {}
    for spec in specs:
        _, n, day, _ = spec
        ds = day.replace("-", "")
        path = directory / f"l{n}-{ds}.html"
        if download and not path.exists():
            for url in (
                source_url("l" + n, day, True),
                ROOT + f"lsInfoR.do?lsiSeq={n}&efYd={ds}",
                ROOT + f"lsInfoR.do?lsiSeq={n}&viewCls=lsInfoP",
            ):
                try:
                    with urlopen(url, timeout=40) as response:
                        raw = response.read(MAX_BYTES + 1)
                    checked(raw, spec)
                except (OSError, ValueError):
                    continue
                with path.open("xb") as dest:
                    dest.write(raw)
                break
        version, record = checked(path.read_bytes(), spec)
        versions.append(version)
        records[path.name] = record
    return versions, records


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--download", action="store_true")
    versions, records = load(**vars(parser.parse_args()))
    print(len(versions), digest(records))
