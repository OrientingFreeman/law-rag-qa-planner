"""347. Collect complete additional Supreme Court application records from the pinned shards."""

from pathlib import Path
from datetime import datetime
import argparse
import re

from .prepare_doctrine194 import original_rows, private, persist, digest
from .run_join344 import core

PIN = "5e0c75a11237dde8c7ff513bf066dcaea78897112aebac3ab318746e64e64bef"


def collect(rows):
    docs = {}
    for row in rows:
        ref = row["사건번호"] or ""
        if row["법원명"] != "대법원" or not re.fullmatch(
            r"(?:\d{2}|\d{4})초(?:기)?\d+", ref
        ):
            continue
        if not row["선고일자"] or str(row["선고일자"]) > "20200926":
            continue
        day = datetime.strptime(str(row["선고일자"]), "%Y%m%d").date().isoformat()
        k = "p" + str(row["판례정보일련번호"])
        if k in docs:
            raise ValueError("duplicate source")
        docs[k] = dict(
            day=day,
            ref=ref,
            body=row["전문"] or "",
            summary=row["판결요지"] or "",
            issue=row["판시사항"] or "",
            articles=row["참조조문"] or "",
            refs=row["참조판례"] or "",
            kind=row["판결유형"] or "",
        )
    return docs


def load(path):
    return core.checked(path / "applications", PIN)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    private(args.out)
    docs = collect(original_rows(args.folder / "parquet"))
    if digest(docs) != PIN:
        raise ValueError("different application archive")
    persist(args.out / "applications", docs)
