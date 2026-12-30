"""Rebuild the exact development proof payload without predicting any model votes.

The old 170 run is referenced by its published digest. Recompute only the data
consumed by 175 and require its *entire* original result and packet to match.
"""

import argparse
from pathlib import Path

from .run_proof175 import (
    DATA,
    PINS,
    prior,
    read,
    persist,
    digest,
    replay,
    freeze,
    verify,
    original_rows,
    layout_for,
    complete,
    common,
    remove_heading,
    Unit,
)
from .run_synthesis import prepare, metadata, AsOf, versions, Application, Generalization, Synthesis
from .exam_contribution import corpus, paper
from .collect_readiness import PIN, BalancedSearch, plan
from .prepare_authorities import allowed, build
from .collect_authorities import AuthorityGraph, diagnose, History
from .run_authorities import Backstop, decide
from .run_transfer162 import apply, extend

CATALOG = "3f4c55de49c79f6673aafa2b09253aef77e7ee89c0df42c81f103f175837682a"


def checked(path, expected):
    data = read(path)
    if digest(data) != expected:
        raise ValueError("changed evidence: " + path.name)
    return data


def sources(folder, out, y):
    prior.registered(y)
    batch, day = paper(folder, y)
    asof = AsOf(corpus(folder, day), versions(folder))
    system = Synthesis(asof, metadata(folder), checked(out / "opinion_links", PIN))
    search = BalancedSearch(system.index, system.graph, system.links.warnings)
    return batch, system, search


def prepare_sources(folder, out):
    if not (out / "opinion_links").exists():
        prepare(folder, out)
    authorities = {}
    for y in prior.YEARS:
        batch, system, search = sources(folder, out, y)
        authorities.update(allowed(search))
        del system, search
    catalog = build(original_rows(folder / "parquet"), authorities)
    if digest(catalog) != CATALOG:
        raise ValueError("authority catalog changed")
    persist(out / "catalog", catalog)
    for y in prior.YEARS:
        _, system, search = sources(folder, out, y)
        graph = AuthorityGraph(search, catalog)
        certs = verify(graph, original_rows(folder / "parquet"))
        if digest(certs) != PINS[y]:
            raise ValueError("source binding changed")
        persist(out / f"check{y%100}", certs)
        del system, search, graph


def review(row, reference, jury, search, backstop):
    """Reproduce the evidence-only projections of 162 and 170, in source order."""
    graph = backstop.graph
    layout = layout_for(row)
    paths, _ = apply(row, layout, reference["checks"], jury, search)
    checks = extend(reference["checks"], paths)
    shared = common(row[0])
    context = not layout.patterns or reference["relative"]
    history = History(shared)
    further = History(shared)
    items = []
    final = []
    reviews = []
    for raw, c, j in zip(layout.claims, checks, jury, strict=True):
        t = remove_heading(raw, layout)
        report = graph.evaluate(t, row[0], j["search"], history, context)
        diag = diagnose(c, j["search"], report["ranking"], context or bool(shared))
        item = dict(report=report, audit=diag)
        supplement = backstop.run(t, item, further, context)
        final.append(decide(c, report, report["paths"] + supplement["paths"], graph))
        reviews.append(dict(diagnostic=diag, supplement=supplement))
        items.append(item)
    arms = dict(complete170=complete(layout, final, reference["relative"]))
    return dict(checks=final, arms=arms, reviews=reviews), items


def reconstruct(folder, out, y):
    batch, system, search = sources(folder, out, y)
    screen = checked(folder / f"screen{y%100}", prior.registered(y)["screened"])
    graph = AuthorityGraph(search, checked(out / "catalog", CATALOG))
    asof = system.index.asof
    app = Application(asof)
    general = Generalization(asof)
    base = []
    for row, s in zip(batch["rows"], screen["records"], strict=True):
        initial = app.analyse(row, s)
        base.append(system.analyse(row, general.analyse(row, initial)))
    refs = dict(records=base)
    backstop = Backstop(graph)
    control = []
    readings = []
    for row, ref, jobs in zip(batch["rows"], base, plan(search, batch, refs), strict=True):
        jury = [dict(search=report) for report, _ in jobs]
        c, items = review(row, ref, jury, search, backstop)
        control.append(c)
        readings.append(items)
    archive = dict(asof.engine.sources)
    for e in system.links.entries:
        k = e["source"] + ".reason." + str(e["start"])
        archive[k] = Unit(k, e["ref"], e["rule"], e["text"], e["source"], e["day"], "located")
    bindings = checked(out / f"check{y%100}", PINS[y])
    result, packet = replay(
        batch, refs, dict(records=control), dict(records=readings), archive, graph, bindings
    )
    # The historical reference names the external model experiment, never the
    # reduced in-memory view above. No scores or choices are imported from it.
    result["reference"] = read(DATA / f"exam_authorities_lock_{y}.json")["result"]
    lock = read(DATA / f"exam_proof175_lock_{y}.json")
    different = [k for k, v in freeze(result).items() if lock[k] != v]
    if different:
        raise ValueError(f"175 replay differs: {different}, {result['audit']['states']}")
    persist(out / f"packet{y%100}", packet)
    persist(out / f"experiment{y%100}", result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--prepare", action="store_true")
    a = p.parse_args()
    if any((d / ".git").exists() for d in (a.out.resolve(), *a.out.resolve().parents)):
        p.error("use private storage outside the repository")
    a.out.mkdir(mode=0o700, parents=True, exist_ok=True)
    if a.prepare:
        prepare_sources(a.folder, a.out)
    else:
        for year in prior.YEARS:
            reconstruct(a.folder, a.out, year)
