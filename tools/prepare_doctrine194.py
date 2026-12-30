"""Extract the pinned criminal Supreme Court archive, without any exam inputs."""

from datetime import datetime
from pathlib import Path
import argparse

from law_rag.reasoning.exam_precedent_sources import DOCKET
from law_rag.reasoning.exam_opinion_links import original_rows
from .run_joint190 import digest, persist, checked

PIN = "1bc48e7ea286bd8572fc9811ef11580e90760c6e4e29deee18d99280a7a428eb"


def private(out):
    if any((p / ".git").exists() for p in (out.resolve(), *out.resolve().parents)):
        raise ValueError("store private material outside git")
    out.mkdir(parents=True, exist_ok=True, mode=0o700)


def collect(rows):
    docs = {}
    for r in rows:
        if (
            r["법원명"] != "대법원"
            or not DOCKET.fullmatch(r["사건번호"] or "")
            or not r["선고일자"]
            or str(r["선고일자"]) > "20200926"
        ):
            continue
        k = "p" + str(r["판례정보일련번호"])
        if k in docs:
            raise ValueError("duplicate source id")
        docs[k] = dict(
            day=datetime.strptime(str(r["선고일자"]), "%Y%m%d").date().isoformat(),
            ref=r["사건번호"],
            body=r["전문"] or "",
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
        raise ValueError("different opinion archive")
    persist(a.out / "court", docs)
