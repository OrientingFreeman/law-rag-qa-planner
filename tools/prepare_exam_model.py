"""Explicit one-time download. Search and inference never fetch model files."""

import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from law_rag.reasoning.exam_embeddings import FILES, MODEL, REVISION, verify


def prepare(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as work:
        for name in FILES:
            dest = directory / Path(name).name
            if dest.exists():
                verify(dest, name)
                continue
            tmp = Path(work) / dest.name
            url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}"
            with urlopen(url, timeout=120) as src, tmp.open("xb") as out:
                shutil.copyfileobj(src, out)
            verify(tmp, name)
            tmp.rename(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    prepare(parser.parse_args().directory)
