"""356. Regenerate dated authority certificates from verified original opinions."""

import argparse
from pathlib import Path
from .run_trial354 import core, span, digest, private, persist
from .prepare_trial354 import DAY
from .restore_proofs187 import verify, original_rows, BalancedSearch, AuthorityGraph
from law_rag.reasoning import exam_editions as library
from law_rag.reasoning.port360_calendar import calendar, dated_engine, stamp

DAYS = {2014: DAY, 2019: "2019-08-17", 2020: "2020-09-26"}


PINS = {
    2014: "6f49a95f727be9d1cbd109f3f26ecfb174f7f7fef5ace2d326a8771981dfa0c3",
    2019: "608b0a7732f70e71a78ba049b4339d74261a4963dff6ee9d6a32406a8fa7dedb",
    2020: "85219ce51cd03025d5d0996094b1c953ce1d55c6e242a95c5a0135c215bad39c",
}


def synthesis(folder, links, history, laws, day):
    modern, versions = calendar(history, laws, day)
    metadata = core.metadata(folder)
    engine = dated_engine(
        day,
        modern,
        versions,
        library.load(folder / "bank"),
        metadata,
        library.load_cache(folder / "new", library.CASE_PIN),
    )
    sy = core.Synthesis(
        core.AsOf(engine, modern),
        metadata,
        core.checked(links / "opinion_links", core.LINKS),
    )
    search = BalancedSearch(sy.index, sy.graph, sy.links.warnings)
    graph = AuthorityGraph(search, core.checked(links / "catalog", span.extra.CATALOG))
    return sy, graph, modern, versions


def notes(folder, edition):
    key = edition["id"]
    archive = (
        folder / "archive" / (key + "-" + edition["day"].replace("-", "") + ".html")
    )
    file = archive if archive.is_file() else folder / "editions" / (key + ".html")
    raw = file.read_bytes()
    parsed = library.parse(key, raw)
    if parsed["rows"] != edition["rows"] or parsed["day"] != edition["day"]:
        raise ValueError("detached revision notes")
    return core.revision_index(raw.decode(), edition), core.revision_notes(
        raw.decode(), edition
    )


def prepare(folder, links, out, year):
    private(out)
    day = DAYS[year]
    laws = library.load_cache(folder / "laws", library.LAW_PIN)
    history = core.checked(folder / "historical", core.src.HISTORY)
    _, graph, modern, _ = synthesis(folder, links, history, laws, day)
    changes = notes(folder, modern[-1])
    cert = verify(graph, original_rows(folder / "parquet"))
    if cert["day"] != day or not cert["verified"]:
        raise ValueError("no dated evidence")
    persist(
        out / f"cert{year}",
        dict(certificate=cert, notes=digest(changes), edition=digest(modern[-1])),
    )


def channels(folder, pool, rules, links, root, year, pin):
    day = DAYS[year]
    docs, laws, history, cases, warnings, decisions = core.src.materials(
        folder, pool, root / "court", root / "extra", root / "ground"
    )
    sy, graph, modern, versions = synthesis(folder, links, history, laws, day)
    snapshot = core.checked(root / "port" / f"cert{year}", pin)
    changes = notes(folder, modern[-1])
    cert = snapshot["certificate"]
    if (
        snapshot["edition"] != digest(modern[-1])
        or snapshot["notes"] != digest(changes)
        or cert["day"] != day
        or set(cert["verified"]) - graph.units.keys()
    ):
        raise ValueError("wrong dated evidence")
    inventory = core.checked(rules / "opinions", core.INVENTORY)
    archive = core.enactment(folder / "archive")
    book = core.Book(core.Timeline(docs, day, modern, warnings, changes[1]), history)
    info = stamp(book, sy.index.asof.engine.bank.edition)
    primary = core.Core(
        core.Fresh(
            book,
            versions,
            cases,
            warnings,
            inventory,
            changes[0],
            archive,
            decisions,
            sy,
        )
    )
    route_book = core.Book(core.Timeline(docs, day, [], warnings), history)
    routes = span.extra.Routes(
        route_book,
        graph,
        cert,
        versions,
        route_book.history,
        span.load(root / "run226"),
        archive,
    )
    if stamp(route_book, modern[-1]) != info:
        raise ValueError("route edition mismatch")
    return primary, routes, info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "links", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("year", type=int, choices=DAYS)
    prepare(**vars(parser.parse_args()))
