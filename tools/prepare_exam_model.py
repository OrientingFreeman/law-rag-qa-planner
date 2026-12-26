"""Explicit one-time download. Search and inference never fetch model files."""

import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from law_rag.reasoning import exam_embeddings, exam_nli_model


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
    parser.add_argument(
        "--nli", action="store_true", help="Prepare the pinned KLUE inference model"
    )
    args = parser.parse_args()
    prepare(args.directory, exam_nli_model if args.nli else exam_embeddings)
