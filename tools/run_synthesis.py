"""Stages 141–148. Offline extraction, replay, controls and pre-grading locks."""

import argparse
from collections import Counter
from pathlib import Path
import os, sqlite3, json
from tools import run_generalization as prev
from tools.probe_generalization import exercise
from tools.exam_contribution import ARMS, CALIBRATION, DATA, read, save, digest
from law_rag.reasoning.exam_application import Application, paired_route, common
from law_rag.reasoning.exam_asof import AsOf, versions
from law_rag.reasoning.exam_decisions import layout_for
from law_rag.reasoning.exam_generalization import Generalization
from law_rag.reasoning.exam_synthesis import Synthesis, recompute
from law_rag.reasoning.exam_history import History
from law_rag.reasoning.exam_lineage import metadata
from law_rag.reasoning.exam_opinion_links import opinion_rows, original_rows, CUTOFF, PIN
from law_rag.reasoning.exam_scope_review import registry
from law_rag.reasoning.exam_analogies import surface
from law_rag.reasoning.exam_mutations import summarize

prior = prev.prior
POLICY = "synthesis.148"
ARMS148 = ARMS + (
    "stage131",
    "stage140",
    "rules140",
    "without_opinions",
    "without_opinions_rules",
    "automatic",
    "automatic_rules",
)


def compare_spans(index):
    """Same normalized character coordinates as the prior manual register."""
    total = Counter(registered=len(registry()))
    for k, r in registry().items():
        if k not in index.entries:
            continue
        u = index.units[k]
        total["available"] += 1
        if digest([u.source, u.ref, u.day, u.title, u.text]) != r["source"]:
            raise ValueError("source drift")
        intervals = []
        for e in index.entries[k]:
            if e.span.kind != "principle":
                continue
            a = len(surface(u.text[: e.span.start])) + int(
                u.text[: e.span.start].rstrip().endswith(".")
            )
            b = len(surface(u.text[: e.span.end]))
            intervals.append([a, b])
        full = surface(u.text)
        if digest("".join(full[a:b] for a, b in r["ranges"])) != r["span"]:
            raise ValueError("invalid range")
        total["single_exact"] += int(len(r["ranges"]) == 1 and r["ranges"][0] in intervals)
        total["contained"] += int(
            all(any(x <= a and b <= y for x, y in intervals) for a, b in r["ranges"])
        )
    return total


def independent_probe(index, exclude):
    """Non-exam extraction smoke sample. No assertion of independent legal labels."""
    selected = {}
    for k in sorted(index.entries, key=digest):
        u = index.units[k]
        if not u.case or u.ref in exclude or u.ref in selected:
            continue
        selected[u.ref] = k
        if len(selected) == 100:
            break
    counts = Counter()
    for k in selected.values():
        counts["dockets"] += 1
        entries = index.entries[k]
        counts["with_candidate"] += int(any(e.span.kind == "principle" for e in entries))
        for e in entries:
            index.verify(k, e)
            counts["resolved"] += 1
    return dict(sample=digest(selected), counts=counts)


def prepare(folder, out):
    data = opinion_rows(original_rows(folder / "parquet"), CUTOFF)
    if digest(data) != PIN:
        raise ValueError("different case extraction")
    save(out / "opinion_links", data)


def construct(folder, out, year, books=()):
    prior.registered(year)
    batch, e, _, s = prior.inputs(folder, year)
    a = AsOf(e, versions(folder))
    system = Synthesis(a, metadata(folder), read(out / "opinion_links"), books)
    return batch, system, s


def replay(folder, out, year, books=()):
    prior.registered(year)
    control = prev.replay(folder, out, year)
    batch, system, screened = construct(folder, out, year, books)
    old_lock = read(DATA / f"exam_generalization_lock_{year}.json")
    a = system.index.asof
    app = Application(a)
    current = Generalization(a)
    fit = read(CALIBRATION)["fit"]
    raw, updated = (read(out / f"{p}{year%100}")["raw"] for p in ("raw", "updated"))
    records = []
    counts = {"prior": Counter(), "added": Counter()}
    exclude = {v["docket"] for v in registry().values()}
    for row, record, s, r, u in zip(
        batch["rows"], control["records"], screened["records"], raw, updated, strict=True
    ):
        layout = layout_for(row)
        result = system.analyse(row, record)
        passage = common(row[0])
        history = History(passage)

        def extra(t, keys):
            return system.derive(t, history, bool(passage), keys)

        tests = exercise(app, current, row, s, record, result, extra)
        for name in counts:
            counts[name].update(tests[name])
        for c in record["checks"]:
            for h in c["retrieval"]["hits"]:
                if h["id"] in system.index.units:
                    exclude.add(system.index.units[h["id"]].ref)
        old = record["arms"]
        votes = {k: old[k] for k in ARMS}
        votes.update(stage131=old["stage131"], stage140=old["integrated"], rules140=old["rules"])
        decisions = {}
        for tag, remove in (
            ("integrated", ()),
            ("without_opinions", ("opinion_",)),
            ("automatic", ("opinion_", "prior_paragraph_list", "application_order_effect")),
        ):
            candidate = recompute(layout, result, remove)
            decision, _ = paired_route(row, candidate, s, r, u, fit, a.units)
            decisions[tag] = decision
            votes[tag] = decision["choice"]
            votes["rules" if tag == "integrated" else tag + "_rules"] = candidate["choice"]
        records.append(
            dict(result, arms=votes, decisions=decisions, decision=decisions["integrated"])
        )
    return dict(
        control,
        policy=POLICY,
        records=records,
        baseline140=digest(control),
        identical140=prev.freeze(control) == old_lock,
        inventory=system.describe(),
        review_links=Counter(
            k for r in records for c in r["checks"] for k in c["analysis"]["existing"]["topics"]
        ),
        original_sources=PIN,
        spans=compare_spans(system.index),
        probe=independent_probe(system.index, exclude),
        mutations={g: summarize(c) for g, c in counts.items()},
    )


def freeze(report):
    if not report["records"]:
        raise ValueError("no paper")
    return {k: v for k, v in report.items() if k not in ("records", "mutations")} | dict(
        result=digest(report),
        questions=len(report["records"]),
        mutations=digest(report["mutations"]),
        predictions={k: digest([r["arms"][k] for r in report["records"]]) for k in ARMS148},
    )


def export(system, path):
    if any((p / ".git").exists() for p in path.resolve().parents):
        raise ValueError("use a private output directory")
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    db = sqlite3.connect(path)
    try:
        system.index.persist(db)
        system.graph.persist(db)
        with db:
            db.execute("CREATE TABLE commentary(source TEXT,page INTEGER,metadata TEXT)")
            db.executemany(
                "INSERT INTO commentary VALUES (?,?,?)",
                [
                    (r["source"], r["page"], json.dumps(r, ensure_ascii=False, sort_keys=True))
                    for r in system.books.rows
                ],
            )
        if db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("broken index")
    finally:
        db.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("prepare", "index", "infer", "replay", "verify"))
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--commentary", nargs=3, action="append", metavar=("PRIVATE_JSON", "ISO_DATE", "KIND")
    )
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.mode == "prepare":
        return prepare(a.folder, a.out)
    if a.mode == "infer":
        return prior.collect(a.folder, a.out)
    books = [(read(Path(file)), day, kind) for file, day, kind in a.commentary or []]
    for year in prior.YEARS:
        if a.mode == "index":
            _, system, _ = construct(a.folder, a.out, year, books)
            export(system, a.out / f"index-{year}.sqlite")
            print(system.describe())
            continue
        report = replay(a.folder, a.out, year, books)
        for name, value in (("experiment", report), ("freeze", freeze(report))):
            path = a.out / f"{name}{year%100}"
            if a.mode == "verify":
                if digest(read(path)) != digest(value):
                    raise ValueError("different " + name)
                print("verified", path.name, digest(value), flush=True)
            else:
                save(path, value)


if __name__ == "__main__":
    main()
