"""One-hop Supreme Court discovery. Pending judgments can never establish truth."""

import argparse
import json
from pathlib import Path
import re
from urllib.parse import quote
from urllib.request import urlopen
from tempfile import NamedTemporaryFile
from law_rag.reasoning.exam_precedent_sources import load_cases
from law_rag.reasoning.exam_sources import (
    MAX_BYTES,
    ROOT,
    frontier,
    load,
    parse,
    pending,
    fingerprint,
)


def download(docket):
    if not re.fullmatch(r"(?:\d{4}|\d\d)(?:도|모)\d+", docket):
        raise ValueError("invalid docket")
    with urlopen(ROOT + "precInfoP.do?evtNo=" + quote(docket), timeout=30) as response:
        return response.read(MAX_BYTES + 1)


def stage(directory, sources, docket, raw):
    if docket not in frontier(sources) or len(raw) > MAX_BYTES:
        raise ValueError("unlinked or oversized source")
    ids = set(re.findall(rb'id="sa-([0-9]{4,8})"', raw))
    if len(ids) != 1:
        raise ValueError("ambiguous judgment")
    key = "p" + ids.pop().decode()
    doc = parse(key, raw)
    if doc["docket"] != docket or key in sources:
        raise ValueError("wrong or already imported judgment")
    target = directory / (key + ".html")
    with NamedTemporaryFile(dir=directory, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(raw)
            f.close()
            target.hardlink_to(tmp)
        finally:
            tmp.unlink(missing_ok=True)
    return doc


def discover(cache, directory, limit=0, only=None, *, precedents=None):
    if not 0 <= limit <= 20:
        raise ValueError("download limit must be 0..20")
    sources = load(cache)
    if precedents is not None:
        for key, doc in load_cases(precedents).items():
            if key in sources and sources[key].get("docket") != doc["docket"]:
                raise ValueError("source ID conflict")
            # Coalesce references and reasons, including change warnings. Only
            # independently pinned cases may contribute new download targets.
            sources[key] = dict(doc, linked=sorted({e["docket"] for e in doc["citations"]}))
    parents = frontier(sources)
    if only and only not in parents:
        raise ValueError("docket not cited by registered judgments")
    directory.mkdir(parents=True, exist_ok=True)
    existing = pending(sources, directory)
    queue = [
        d
        for d in sorted(parents, key=lambda d: (-len(parents[d]), d))
        if d not in existing and (not only or d == only)
    ]
    failed = []
    for docket in queue[:limit]:
        try:
            existing[docket] = stage(directory, sources, docket, download(docket))
        except (OSError, ValueError, KeyError) as exc:
            failed.append(dict(docket=docket, error=str(exc)[:160]))
    return dict(
        references=len(parents),
        attempts=min(len(queue), limit),
        failed=failed,
        pending={
            d: dict(
                id=doc["id"],
                cited_by=parents[d],
                day=doc["day"],
                digest=fingerprint(doc),
                count=len(doc["rows"]),
            )
            for d, doc in existing.items()
        },
        remaining=[d for d in queue if d not in existing],
        review_required=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--download-limit", type=int, default=0)
    parser.add_argument("--docket")
    parser.add_argument("--precedents", type=Path, help="Also use verified stage-31 citations")
    args = parser.parse_args()
    result = discover(
        args.cache, args.directory, args.download_limit, args.docket, precedents=args.precedents
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["failed"]:
        raise SystemExit(1)
