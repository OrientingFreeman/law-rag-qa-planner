"""Build, replay and verify development proofs without importing a scorer."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from .collect_authorities import (
    load,
    prior,
    DATA,
    read,
    save,
    digest,
    layout_for,
    remove_heading,
    common,
    truth,
)
from .run_authorities import freeze as freeze170
from law_rag.reasoning.exam_all_claims import complete
from law_rag.reasoning.exam_case_transfer import allegations
from law_rag.reasoning.exam_opinion_links import original_rows, OpinionLinks, Unit
from law_rag.reasoning.exam_commentary import requested
from law_rag.reasoning.exam_authority_review import SECONDARY
from law_rag.reasoning.exam_claim_audit import ticket, inventory, obstacle
from law_rag.reasoning.exam_guard_proof import Resolver, merge
from law_rag.reasoning.exam_reason_binding import verify
from law_rag.reasoning.exam_grounded_search import LegalIndex

ARMS = ("complete170", "pairs174", "complete175")
PINS = {
    2019: "f1a9fa547660b68282bbe95af1ccf9c7f2f4ff44cb0a5a680d05d0aab9bcc1ed",
    2020: "9eeb01d507eff42609384bae450de08c965c085d8a3166cd3864e6e9b738fcfe",
}


def fingerprint():
    root = Path(__file__).resolve().parents[1]
    files = list((root / "law_rag/reasoning").glob("exam_*.py"))
    files.extend((root / "tools").glob("*proof175.py"))
    return digest({str(f.relative_to(root)): sha256(f.read_bytes()).hexdigest() for f in files})


def restore(a, y):
    prior.registered(y)
    batch, base, _, _, graph = load(a.folder, a.baseline, a.old, a.last, a.reference, y)
    control = read(a.reference / f"experiment{y%100}")
    readings = read(a.reference / f"readings{y%100}")
    if (
        freeze170(control) != read(DATA / f"exam_authorities_lock_{y}.json")
        or digest(batch) != control["batch"]
        or digest(readings) != control["readings"]
        or graph.describe() != control["inventory"]
        or control["year"] != y
    ):
        raise ValueError("unexpected input")
    archive = dict(graph.index.asof.engine.sources)
    for e in OpinionLinks(graph.index, read(a.baseline / "opinion_links")).entries:
        key = e["source"] + ".reason." + str(e["start"])
        archive[key] = Unit(key, e["ref"], e["rule"], e["text"], e["source"], e["day"], "located")
    return batch, base, control, readings, archive, graph


def reliance(check):
    """Proxy for dependence on curated anchors and domain-specific projections."""
    if truth(check) is None:
        return "undecided"

    def category(method):
        if method.startswith(("reviewed_", "opinion_")) or method in {
            "corroborated_order",
            "related_holdings",
        }:
            return "curated"
        if method in {
            "conditional_discretion",
            "listed_duty",
            "arrest_class",
            "linked_period",
            "opportunity_and_effect",
            "ineffective_waiver",
            "default_counterexample",
            "object_of_proof",
            "required_element",
            "nonapplication",
            "single_consequence",
            "quoted_definition",
        }:
            return "specialized"
        return "other"

    methods = {category(p["method"]) for p in check["proofs"]}
    return (
        "other" if "other" in methods else "specialized" if "specialized" in methods else "curated"
    )


def question(row, control, relative, items, resolver, index, tickets, stats, archive):
    layout = layout_for(row)
    stem = row[0]
    shared = common(stem)
    blocked = bool(
        relative
        or shared
        or not layout.patterns
        or set(requested(stem)) & (SECONDARY | {"constitutional"})
    )
    checks = control["checks"]
    if control["arms"]["complete170"] != complete(layout, checks, relative):
        raise ValueError("different control")
    logs = []
    first = []
    final = []
    for raw, c, review, item in zip(layout.claims, checks, control["reviews"], items, strict=True):
        if c["claim"] != digest([stem, c["label"], raw]) or c["claim"] != item["audit"]["claim"]:
            raise ValueError("misaligned claim")
        text = remove_heading(raw, layout)
        hits = index.find(stem, text)
        old_ids = [h["id"] for h in item["report"]["ranking"]]
        keys = list(dict.fromkeys(hits["ids"] + old_ids + review["supplement"]["ids"]))
        pairs, rules = ([], []) if blocked or allegations(text) else resolver.derive(text, keys)
        a = merge(c, pairs)
        b = merge(c, pairs + rules)
        first.append(a)
        final.append(b)
        used = {k for p in b["proofs"] for k in p["ids"]}
        pool = sorted(set(keys) | used)
        units = [resolver.units.get(k) or archive[k] for k in pool]
        mapped = {u.key: digest(u.text) for u in units}
        if any(
            mapped[k] != h for p in b["proofs"] for k, h in zip(p["ids"], p["hashes"], strict=True)
        ):
            raise ValueError("detached evidence")
        record = ticket(c["claim"], resolver.g.day, text, shared, units)
        tickets.append(record)
        previous = {k for p in c["proofs"] for k in p["ids"] if k in resolver.g.units}
        if previous:
            stats["reference_claims"] += 1
            for name, order in (
                ("bm25", hits["channels"]["bm25"]),
                ("scoped", hits["channels"]["scoped"]),
                ("prior", old_ids),
                ("expanded", hits["ids"]),
            ):
                stats[name + "_any5"] += bool(previous.intersection(order[:5]))
                stats[name + "_any"] += bool(previous.intersection(order))
                stats[name + "_all"] += previous.issubset(order)
        stats["relies_" + reliance(b)] += 1
        new = truth(c) is None and truth(b) is not None
        stats["gained"] += new
        if new:
            stats["gained_" + reliance(b)] += 1
        stats["withdrawn"] += truth(c) is not None and truth(b) is None
        stats["conflicts"] += b["state"] == "CONFLICT"
        stats["pairs"] += len(pairs)
        stats["rules"] += len(rules)
        stats["bound_case_hits"] += any(k in resolver.verified for k in keys)
        stats["new_sources_required"] += new and all(
            not set(p["ids"]) & set(old_ids) for p in b["proofs"]
        )
        stats["missing_refs"] += len(hits["missing"])
        stats["held_context"] += blocked
        logs.append(
            dict(
                id=record["id"],
                claim=c["claim"],
                before=obstacle(c, review["diagnostic"]),
                prior=c["state"],
                retrieved=hits,
                methods=[p["method"] for p in b["proofs"]],
                introduced=[p["method"] for p in pairs + rules],
                proofs=digest(b["proofs"]),
                after=b["state"],
                from_archive=sorted(used - set(resolver.units)),
            )
        )
    arms = {
        k: complete(layout, cs, relative)
        for k, cs in zip(ARMS, (checks, first, final), strict=True)
    }
    return dict(checks=final, pairs=first, arms=arms, audit=logs, relative=relative)


def replay(batch, base, control, readings, archive, graph, bindings):
    y = batch["year"]
    if digest(bindings) != PINS[y]:
        raise ValueError("different source bindings")
    resolver = Resolver(graph, bindings)
    index = LegalIndex(graph.units, graph.day, bindings["links"])
    tickets = []
    stats = Counter()
    rows = [
        question(row, old, ref["relative"], items, resolver, index, tickets, stats, archive)
        for row, old, ref, items in zip(
            batch["rows"], control["records"], base["records"], readings["records"], strict=True
        )
    ]
    tickets.sort(key=lambda t: t["id"])
    return (
        dict(
            year=y,
            day=graph.day,
            version=175,
            code=fingerprint(),
            batch=digest(batch),
            reference=digest(control),
            certificates=digest(bindings),
            sources=bindings["stats"],
            packet=digest(tickets),
            audit=inventory(rows),
            diagnostics=stats,
            records=rows,
        ),
        tickets,
    )


def freeze(r):
    if not r["records"] or any(set(row["arms"]) != set(ARMS) for row in r["records"]):
        raise ValueError("incomplete comparison")
    return {
        k: r[k]
        for k in ("version", "year", "code", "day", "packet", "certificates", "reference", "batch")
    } | dict(
        questions=len(r["records"]),
        result=digest(r),
        predictions={k: digest([v["arms"][k] for v in r["records"]]) for k in ARMS},
    )


def persist(path, value, check=False):
    if check or path.exists():
        if digest(read(path)) != digest(value):
            raise ValueError("changed " + path.name)
        print("verified", path.name, digest(value))
    else:
        save(path, value)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("prepare", "replay", "verify"))
    for name in ("folder", "baseline", "old", "last", "reference", "out"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    for y in prior.YEARS:
        args = restore(a, y)
        cert = a.out / f"check{y%100}"
        if a.mode == "prepare":
            bindings = verify(args[-1], original_rows(a.folder / "parquet"))
            if digest(bindings) != PINS[y]:
                raise ValueError("source drift")
            persist(cert, bindings)
            continue
        result, tickets = replay(*args, read(cert))
        print(y, result["audit"]["states"], result["diagnostics"], flush=True)
        for prefix, data in (
            ("packet", tickets),
            ("experiment", result),
            ("freeze", freeze(result)),
        ):
            persist(a.out / f"{prefix}{y%100}", data, a.mode == "verify")
