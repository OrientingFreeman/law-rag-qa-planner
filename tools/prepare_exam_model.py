"""Explicit one-time download. Search and inference never fetch model files."""

import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from urllib.request import urlopen, Request
from http.client import IncompleteRead

from law_rag.reasoning.exam_variants import MODELS, Variant
from law_rag.reasoning import (
    exam_pair_rank,
    exam_embeddings,
    exam_nli_model,
    exam_llm_model,
    exam_live,
)


def download_gguf(url, target, size=5680522464, chunk=32 * 1024**2):
    """Use bounded transfers and verify both byte positions and length before writing."""
    with target.open("xb") as out:
        for start in range(0, size, chunk):
            end = min(size, start + chunk) - 1
            part = f"{start}-{end}"
            for attempt in range(3):
                try:
                    req = Request(url, headers={"Range": f"bytes={part}"})
                    with urlopen(req, timeout=120) as src:
                        if (
                            src.status != 206
                            or src.headers.get("Content-Range") != f"bytes {part}/{size}"
                        ):
                            raise ValueError("unexpected model byte range")
                        data = src.read(end - start + 2)
                        if len(data) != end - start + 1:
                            raise IncompleteRead(data)
                    break
                except (IncompleteRead, OSError):
                    if attempt == 2:
                        raise
            out.write(data)


def prepare(directory, spec=exam_embeddings):
    def verify(path, name):
        exam_embeddings.verify(
            path, name, files=spec.FILES, model=spec.MODEL, revision=spec.REVISION
        )

    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as work:
        for name in spec.FILES:
            dest = directory / Path(name).name
            if dest.exists():
                verify(dest, name)
                continue
            tmp = Path(work) / dest.name
            url = f"https://huggingface.co/{spec.MODEL}/resolve/{spec.REVISION}/{name}"
            if isinstance(spec, Variant):
                download_gguf(url, tmp, spec.size)
            elif spec is exam_live:
                download_gguf(url, tmp)
            else:
                with urlopen(url, timeout=120) as src, tmp.open("xb") as out:
                    shutil.copyfileobj(src, out)
            verify(tmp, name)
            tmp.rename(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--llm", action="store_true", help="Prepare pinned Qwen3 for local structured extraction"
    )
    group.add_argument("--nli", action="store_true", help="Prepare the pinned KLUE inference model")
    group.add_argument(
        "--live", action="store_true", help="Prepare pinned Qwen3.5 GGUF for exam inference"
    )
    group.add_argument("--compare", choices=MODELS, help="Download a pinned comparison model")
    group.add_argument(
        "--reranker", action="store_true", help="Prepare the pinned multilingual pair model"
    )
    args = parser.parse_args()
    if args.reranker:
        prepare(args.directory, exam_pair_rank)
        raise SystemExit(0)
    spec = (
        exam_live
        if args.live
        else exam_llm_model if args.llm else exam_nli_model if args.nli else exam_embeddings
    )
    prepare(args.directory, MODELS[args.compare] if args.compare else spec)
