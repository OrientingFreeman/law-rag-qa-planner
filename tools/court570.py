"""Build a private reasoning corpus directly from the pinned public court shards."""

from datetime import datetime
from hashlib import sha256
from pathlib import Path
import json
import re
from law_rag.reasoning.exam_library import FILES, COLUMNS
from law_rag.reasoning.exam_live import digest


def cases(folder):
    import pyarrow.parquet as pq

    seen = set()
    for name, pin in FILES.items():
        with (folder / name).open("rb") as f:
            h = sha256()
            for chunk in iter(lambda: f.read(1024**2), b""):
                h.update(chunk)
            if h.hexdigest() != pin:
                raise ValueError("changed court shard")
            f.seek(0)
            for batch in pq.ParquetFile(f).iter_batches(
                512, columns=COLUMNS + ["전문"]
            ):
                for d in batch.to_pylist():
                    if d["법원명"] != "대법원" or "형사소송" not in (
                        d["참조조문"] or ""
                    ):
                        continue
                    key = "p" + str(d["판례정보일련번호"])
                    if not re.fullmatch(r"p\d+", key) or key in seen:
                        raise ValueError("invalid or duplicate source")
                    day = (
                        datetime.strptime(str(d["선고일자"]), "%Y%m%d")
                        .date()
                        .isoformat()
                    )
                    if day > "2020-09-26":
                        continue
                    seen.add(key)
                    yield dict(
                        key=key,
                        day=day,
                        ref=d["사건번호"] or "",
                        heading=d["판시사항"] or "",
                        summary=d["판결요지"] or "",
                        body=d["전문"] or "",
                    )


if __name__ == "__main__":
    import sys
    from tools.prepare_discovery import fetch, DATASET, REV

    folder = Path(sys.argv[1])
    if "--download" in sys.argv:
        for name, pin in FILES.items():
            fetch(
                [
                    f"https://huggingface.co/datasets/{DATASET}/resolve/{REV}/data/{name}"
                ],
                folder / name,
                checksum=pin,
            )
    rows = list(cases(folder))
    print(len(rows), digest(rows))
    with (folder / "court570.json").open("x") as f:
        json.dump(rows, f, ensure_ascii=False)
