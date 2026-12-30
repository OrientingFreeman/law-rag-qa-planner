"""Reconstruct a dated authority pool and the registered eight-passage diagnostic."""

import argparse
from pathlib import Path
from datetime import datetime
from hashlib import sha256

from .prepare_reasoning import SPLIT, extract, validate
from .run_proof175 import prior, read, persist, layout_for, remove_heading, common, digest
from .collect_panel import BINDINGS
from law_rag.reasoning.evidence_panel import PANELS, bind
from law_rag.reasoning.exam_opinion_links import original_rows
from law_rag.reasoning.exam_sources import numbered, tidy
from law_rag.reasoning.exam_precedent_sources import (
    pair_legacy,
    citations,
    catalog,
    supplement_catalog,
    case_specs,
)
from law_rag.reasoning.exam_library import load_cache, CASE_PIN
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_reason_catalog import extract as describe
from law_rag.reasoning.exam_reason_binding import attest
from law_rag.reasoning.exam_hybrid import BM25


def acquire(folder):
    """Acquire only the two development papers and pinned authority sets."""
    from urllib.parse import quote
    from .prepare_discovery import fetch, prepare, prepare_laws

    for y in prior.YEARS:
        prior.registered(y)
        url = "https://alltests.ai.kr/gong7/" + quote(f"{y}-국가직-7급-형사소송법/")
        fetch([url] * 3, folder / f"{y}.html", checksum=read(SPLIT)["controls"][str(y)])
        batch(folder, y)
    prepare(folder / "parquet", folder / "new", True)
    prepare_laws(folder / "editions", folder / "laws", True)


def batch(folder, y):
    prior.registered(y)
    split = read(SPLIT)
    raw = (folder / f"{y}.html").read_bytes()
    if sha256(raw).hexdigest() != split["controls"][str(y)]:
        raise ValueError("different input")
    b = dict(year=y, rows=extract(raw, 20), overlaps=split["papers"][str(y)]["overlaps"])
    validate(b)
    return b


def assertions(b):
    day = validate(b)
    for row in b["rows"]:
        layout = layout_for(row)
        for label, raw in zip(layout.labels, layout.claims, strict=True):
            yield digest([row[0], label, raw]), dict(
                claim=remove_heading(raw, layout), context=common(row[0]), day=day
            )


def sections(row):
    try:
        a, b = (numbered(tidy(row[key] or "")) for key in ("판시사항", "판결요지"))
    except ValueError:
        return {}
    if not a or a.keys() != b.keys():
        return {}
    parts = pair_legacy({k: dict(title=a[k], text=v) for k, v in b.items()})
    return {
        k: u for k, u in parts.items() if not u.get("unpaired_group") and u["text"] and u["title"]
    }


def build(folder):
    claims = {k: v for y in prior.YEARS for k, v in assertions(batch(folder, y))}
    idx = BM25({k: v["claim"] for k, v in claims.items()})
    panel = {}
    target = {p.key: t for t, p in PANELS.items()}
    docs = load_cache(folder / "new", CASE_PIN)
    registry = docs | catalog() | supplement_catalog() | case_specs(expansion=True)
    limit = max(v["day"] for v in claims.values())
    cases = {}
    warnings = {}
    for row in original_rows(folder / "parquet"):
        if row["법원명"] != "대법원" or not row["선고일자"]:
            continue
        day = datetime.strptime(str(row["선고일자"]), "%Y%m%d").date().isoformat()
        if day > limit:
            continue
        src = "p" + str(row["판례정보일련번호"])
        ref = row["사건번호"]
        for edge in citations(ref, row["참조판례"] or "", [row["판결요지"] or ""]):
            if edge["change_review"]:
                docket = edge["docket"]
                warnings[docket] = min(warnings.get(docket, day), day)
        if src not in registry or ref != registry[src]["docket"]:
            continue
        meta = describe(row)
        if not meta:
            continue
        doc = dict(meta, ref=ref, day=day)
        for n, part in sections(row).items():
            k = src + "." + n
            u = Unit(k, ref, part["title"], part["text"], src, day, "discovery")
            if k in cases:
                raise ValueError("duplicate case")
            verified = [p for p in attest(u, doc, row) if p["kind"] == "whole"]
            cases[k] = dict(
                body=u.text,
                ref=ref,
                source=src,
                day=day,
                certificate=verified[0] if verified else None,
            )
            if k in target:
                tag = target[k]
                ranked = idx.rank(u.text)
                best = max(ranked, key=ranked.get)
                if list(ranked.values()).count(ranked[best]) != 1:
                    raise ValueError("panel tie")
                pin = bind(
                    PANELS[tag], cases[k], claims[best]["day"], doc, row["전문"], row["판결요지"]
                )
                panel[tag] = dict(claim=best, source=k, pin=pin)
    if digest({k: v["pin"] for k, v in panel.items()}) != BINDINGS or len(
        {p["claim"] for p in panel.values()}
    ) != len(PANELS):
        raise ValueError("panel drift")
    return dict(cases=cases, warnings=warnings, panel=panel, claims=claims)


POOL = "75c73bdd32608c8e097ff079898d27364a92e60f008e23010bf870aba3301fed"


def load_pool(out):
    data = read(out / "pool")
    if digest(data) != POOL:
        raise ValueError("different authority pool")
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--download", action="store_true")
    a = p.parse_args()
    if a.download:
        acquire(a.folder)
    a.out.mkdir(exist_ok=True, parents=True)
    for y in prior.YEARS:
        persist(a.out / str(y), batch(a.folder, y))
    obj = build(a.folder)
    if digest(obj) != POOL:
        raise ValueError("authority snapshot drift")
    persist(a.out / "pool", obj)
    print(len(obj["cases"]), len(obj["claims"]), len(obj["panel"]))
