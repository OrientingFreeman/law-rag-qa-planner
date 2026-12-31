"""Prepare source-bound alternative proof paths. Never read first-pass answers."""

from pathlib import Path
from hashlib import sha256
import argparse
from . import collect274 as core
from .collect274 import (
    src,
    YEARS,
    checked,
    persist,
    digest,
    private,
    Book,
    Timeline,
    subjects,
    system,
    tasks,
    enactment,
)
from .restore_proofs187 import AuthorityGraph, BalancedSearch, CATALOG, PINS
from .prepare_structure226 import load
from law_rag.reasoning.integrated274_routes import Routes


def code():
    root = Path(__file__).resolve().parents[1]
    return digest(
        [
            core.code(),
            [
                sha256(p.read_bytes()).hexdigest()
                for p in (Path(__file__), root / "law_rag/reasoning/integrated274_routes.py")
            ],
        ]
    )


def router(book, sy, catalog, certificates, laws, history, editions, archive):
    search = BalancedSearch(sy.index, sy.graph, sy.links.warnings)
    return Routes(
        book, AuthorityGraph(search, catalog), certificates, laws, history, editions, archive
    )


def collect(folder, pool, links, court, editions, supplement, source, out, reverse=False):
    private(out)
    docs, laws, history, _, warnings, _ = src.materials(folder, pool, court, supplement, source)
    statutes = checked(folder / "historical", src.HISTORY)
    extra = load(editions)
    catalog = checked(links / "catalog", CATALOG)
    archive = enactment(folder / "archive")
    for y in YEARS:
        batch, day = subjects(pool, y)
        book = Book(Timeline(docs, day, [], warnings), history)
        certificates = checked(links / f"check{y%100}", PINS[y])
        engine = router(
            book, system(folder, links, day), catalog, certificates, laws, statutes, extra, archive
        )
        print(day, "ready", flush=True)
        items = tasks(batch)
        paths = {}
        for q in reversed(items) if reverse else items:
            found, report = engine.search(q)
            paths[q.key] = dict(paths=found, detail=report)
        persist(out / f"routes{y}", dict(code=code(), day=day, answers=paths))
        del engine, book


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool", "links", "court", "editions", "supplement", "source", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--reverse", action="store_true")
    collect(**vars(p.parse_args()))
