"""Explicit one-time download. Search and inference never fetch model files."""

import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from law_rag.reasoning import exam_embeddings, exam_nli_model, exam_llm_model, exam_live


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
    args = parser.parse_args()
    spec = (
        exam_live
        if args.live
        else exam_llm_model if args.llm else exam_nli_model if args.nli else exam_embeddings
    )
    prepare(args.directory, spec)
