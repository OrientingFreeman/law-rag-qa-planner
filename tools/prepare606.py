"""Pin the old reader's answer-free retrieval lists, never predictions or keys."""

from pathlib import Path
import json
import sys
from tools.measure588 import SOURCES, pages, digest
from law_rag.reasoning.auto600 import Reader


def prepare(root):
    docs = json.loads((root / "court570.json").read_bytes())
    if digest(docs) != SOURCES:
        raise ValueError("corpus drift")
    reader = Reader(docs)
    ranking = {
        q.key: reader.rank(q)
        for _, _, groups in pages(root, False)
        for _, g in groups
        for _, _, q in g
    }
    if len(ranking) != 243:
        raise ValueError("missing queries")
    print(digest(ranking))
    with (root / "ranks606.json").open("x") as out:
        json.dump(ranking, out, sort_keys=True)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
