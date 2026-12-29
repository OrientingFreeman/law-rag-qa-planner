"""Pinned additional authorities for discovery. Never insert these rows into the proof index."""

from datetime import datetime
from hashlib import sha256
import json
import re

from .exam_authorities import Unit
from .exam_precedent_sources import (
    catalog,
    supplement_catalog,
    case_specs,
    DOCKET,
    OPINION,
    pair_legacy,
    citations,
)
from .exam_sources import fingerprint, numbered, tidy

DATASET = "joonhok-exo-ai/korean_law_open_data_precedents"
REV = "0e2049bf3f3bae288b40e95a0553923d8d5246c0"
FILES = {
    f"train-{i:05d}-of-00005.parquet": h
    for i, h in enumerate(
        (
            "c8f294b33ff2bc04f7645f2bf0a8d973a48a6fee961181baddd149dfa1993489",
            "21fde1aa8b622deb3035c2aeacc07cd6109b171787409f6e68cfc0de4ba87700",
            "dd543900c75d8589992f76febfee17e9d378b1405c1d373c2a751246d3cf64af",
            "3783a7520b1d9f37527d289735e9066156b16d94718b434abb8c1ffa78748999",
            "05aff2a46d138fdcc1f13aef6ad5dcbb2837c5ebca842bdc70b784906699de34",
        )
    )
}
COLUMNS = "판례정보일련번호 사건번호 선고일자 법원명 판시사항 판결요지 참조조문 참조판례".split()
CASE_PIN = "fd0ea8a9b77516eb84ff84868317f5aff1bc6ca83bd5bc2a02380e948bf90f2c"


def rows(directory):
    import pyarrow.parquet as pq

    for name, expected in FILES.items():
        path = directory / name
        with path.open("rb") as f:
            h = sha256()
            for data in iter(lambda: f.read(1024**2), b""):
                h.update(data)
            if h.hexdigest() != expected:
                raise ValueError("wrong case shard " + name)
            f.seek(0)
            for batch in pq.ParquetFile(f).iter_batches(1024, columns=COLUMNS):
                yield from batch.to_pylist()


def collect(records):
    prior = catalog() | supplement_catalog() | case_specs(expansion=True)
    seen = {v["docket"] for v in prior.values()}
    docs = {}
    for d in records:
        docket = d["사건번호"] or ""
        key = "p" + str(d["판례정보일련번호"])
        if (
            d["법원명"] != "대법원"
            or not DOCKET.fullmatch(docket)
            or key in prior
            or docket in seen
            or "형사소송" not in (d["참조조문"] or "")
            or not re.fullmatch(r"p\d{4,8}", key)
        ):
            continue
        title, body = (tidy(d[x] or "") for x in ("판시사항", "판결요지"))
        if (
            not title
            or not body
            or OPINION.search(title + body)
            or "<" in body
            or "다수의견" in body
        ):
            continue
        try:
            day = datetime.strptime(str(d["선고일자"]), "%Y%m%d").date().isoformat()
            t, b = numbered(title), numbered(body)
        except ValueError:
            continue
        if t.keys() != b.keys() or not all(t.values()) or not all(b.values()):
            continue
        pairs = pair_legacy({n: dict(title=t[n], text=v) for n, v in b.items()})
        if any(x.get("unpaired_group") for x in pairs.values()):
            continue
        if key in docs:
            raise ValueError("duplicate source id")
        changed = sorted(
            {
                x["docket"]
                for x in citations(docket, d["참조판례"] or "", [body])
                if x["change_review"]
            }
        )
        docs[key] = dict(day=day, docket=docket, rows=pairs, changed=changed)
        seen.add(docket)
    return docs


def load_cache(path, pin):
    data = json.loads(path.read_text(encoding="utf8"))
    if fingerprint(data) != pin:
        raise ValueError("unregistered or changed discovery cache")
    return data


def extend_cases(engine, docs):
    eligible = {k: d for k, d in docs.items() if d["day"] <= engine.day}
    warnings = engine.changed | {v for d in eligible.values() for v in d["changed"]}
    # Exclude newly flagged references from retrieval as well as rule lookups.
    engine.changed.update(warnings)
    for k, u in list(engine.sources.items()):
        if u.case and u.ref in warnings:
            del engine.sources[k]
    for key, d in eligible.items():
        if d["docket"] in warnings:
            continue
        for n, r in d["rows"].items():
            name = f"{key}.{n}"
            if name in engine.sources:
                raise ValueError("duplicate discovery unit")
            engine.sources[name] = Unit(
                name, d["docket"], r["title"], r["text"], key, d["day"], "discovery"
            )
