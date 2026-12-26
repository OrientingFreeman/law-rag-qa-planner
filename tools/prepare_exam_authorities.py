"""Build a verified, local authority cache. Network access is an explicit import step only."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
import time

from law_rag.reasoning.exam_sources import (
    MAX_BYTES,
    SCHEMA,
    fingerprint,
    manifest,
    parse,
    source_url,
    verify,
)


def fetch(key, spec):
    url = source_url(key, spec["day"], download=True)
    for attempt in range(3):
        try:
            with urlopen(url, timeout=45) as response:
                return response.read(MAX_BYTES + 1)
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def prepare(output, directory=None, *, download=False, statutes_only=False):
    specs = manifest()
    keys = sorted(k for k in specs if not statutes_only or k.startswith("l"))
    cache = {}
    if output.exists():
        if output.stat().st_size > MAX_BYTES:
            raise ValueError("oversized cache")
        data = json.loads(output.read_text("utf-8"))
        if data.get("schema") != SCHEMA:
            raise ValueError("unrecognized cache")
        for doc in data["sources"]:
            verify(doc, specs)
            if doc["id"] in cache:
                raise ValueError("repeated source in existing cache")
            cache[doc["id"]] = doc

    def read(key):
        if key in cache and directory is None:
            return cache[key]
        if directory is not None:
            with (directory / (key + ".html")).open("rb") as src:
                raw = src.read(MAX_BYTES + 1)
        elif download:
            raw = fetch(key, specs[key])
        else:
            raise ValueError("use --download or --html-dir for missing sources")
        doc = parse(key, raw)
        verify(doc, specs)
        return doc

    with ThreadPoolExecutor(max_workers=2) as pool:
        docs = list(pool.map(read, keys))
    # A partial or failed update never displaces an existing bank.
    cache.update((d["id"], d) for d in docs)
    docs = [cache[k] for k in sorted(cache)]
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", dir=output.parent, encoding="utf-8", delete=False) as f:
        tmp = Path(f.name)
        try:
            json.dump(dict(schema=SCHEMA, sources=docs), f, ensure_ascii=False)
            f.close()
            tmp.replace(output)
        finally:
            tmp.unlink(missing_ok=True)
    return dict(sources=len(docs), digest=fingerprint(docs), review_required=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--html-dir", type=Path, help="Import <source ID>.html offline")
    mode.add_argument("--download", action="store_true")
    parser.add_argument("--statutes-only", action="store_true")
    args = parser.parse_args()
    try:
        print(
            json.dumps(
                prepare(
                    args.output,
                    args.html_dir,
                    download=args.download,
                    statutes_only=args.statutes_only,
                )
            )
        )
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
