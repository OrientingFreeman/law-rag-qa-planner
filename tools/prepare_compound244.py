"""Add Supreme Court access/retrial opinions outside the criminal docket subset."""

import argparse
from datetime import datetime
from pathlib import Path
from .prepare_doctrine194 import private, persist, digest, original_rows

PIN = "4b7b21dd666f24a9a822c2d0d6c4d843fcb35412051a3138a8642df16dc70541"


def collect(rows):
    docs = {}
    for r in rows:
        if r["법원명"] != "대법원" or not r["선고일자"] or str(r["선고일자"]) > "20200926":
            continue
        text = "".join(((r["판시사항"] or "") + (r["판결요지"] or "")).split())
        if "재심" not in text or "접견" not in text:
            continue
        k = "p" + str(r["판례정보일련번호"])
        if k in docs:
            raise ValueError("duplicate supplemental judgment")
        docs[k] = dict(
            day=datetime.strptime(str(r["선고일자"]), "%Y%m%d").date().isoformat(),
            ref=r["사건번호"],
            body=r["전문"],
            summary=r["판결요지"] or "",
            issue=r["판시사항"] or "",
            articles=r["참조조문"] or "",
            refs=r["참조판례"] or "",
            kind=r["판결유형"] or "",
        )
    return docs


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    private(a.out)
    docs = collect(original_rows(a.folder / "parquet"))
    if digest(docs) != PIN:
        raise ValueError("different archive")
    persist(a.out / "supplement", docs)
