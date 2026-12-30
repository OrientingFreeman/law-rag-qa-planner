"""Rebuild the full-vector review before grading. Only development batches are allowed."""

import argparse
from collections import Counter
from pathlib import Path
from hashlib import sha256
from .collect_authorities import (
    arguments,
    setup,
    gather,
    read,
    save,
    digest,
    DATA,
    prior,
    History,
    common,
    layout_for,
    remove_heading,
)
from law_rag.reasoning.exam_all_claims import complete, truth
from law_rag.reasoning.exam_authority_review import decide, Backstop, proposal
from law_rag.reasoning.exam_commentary_audit import audit

VERSION = "authority.170"
ARMS = ("legacy162", "complete162", "search", "reviewed", "complete170")


def fingerprint():
    root = Path(__file__).resolve().parents[1]
    files = list((root / "law_rag/reasoning").glob("exam_*.py"))
    files += list((root / "tools").glob("*authorities.py"))
    return digest({str(f.relative_to(root)): sha256(f.read_bytes()).hexdigest() for f in files})


def review_row(row, reference, prev, items, backstop):
    layout = layout_for(row)
    hist = History(common(row[0]))
    relative = reference["relative"]
    start = prev["checks"]
    checked = []
    extra = []
    initial = []
    reviews = []
    for raw, item, c in zip(layout.claims, items, start, strict=True):
        t = remove_heading(raw, layout)
        report = item["report"]
        additional = backstop.run(t, item, hist, not layout.patterns or relative)
        paths = report["paths"]
        initial.append(update_check(c, paths))
        checked.append(decide(c, report, paths, backstop.graph))
        final = decide(c, report, paths + additional["paths"], backstop.graph)
        extra.append(final)
        reviews.append(
            dict(diagnostic=item["audit"], supplement=additional, advice=proposal(final, item))
        )

    def pick(checks):
        return complete(layout, checks, relative)

    return dict(
        arms=dict(
            legacy162=prev["arms"]["integrated"],
            complete162=pick(start),
            search=pick(initial),
            reviewed=pick(checked),
            complete170=pick(extra),
        ),
        checks=extra,
        reviews=reviews,
    )


def update_check(c, paths):
    from law_rag.reasoning.exam_independent import update

    return update(dict(c, proofs=c["proofs"] + paths)) if paths else c


def aggregate(records, readings, prev):
    stats = Counter()
    submitted = Counter()
    failures = Counter()
    reasons = Counter()
    advice = Counter()
    queue = []
    for i, (r, items, old) in enumerate(
        zip(records, readings["records"], prev["records"], strict=True), 1
    ):
        diagnostic = []
        for c, item, before, view in zip(
            r["checks"], items, old["checks"], r["reviews"], strict=True
        ):
            report = item["report"]
            audit = item["audit"]
            stats["claims"] += 1
            stats["confirmed"] += truth(c) is not None
            stats["additional"] += truth(c) is not None and truth(before) is None
            stats["withdrawn"] += truth(c) is None and truth(before) is not None
            stats["conflicts"] += c["state"] == "CONFLICT"
            stats["changes_of_sign"] += (
                truth(c) is not None and truth(before) is not None and truth(c) != truth(before)
            )
            stats["multiple_issues"] += len(report["issues"]) > 1
            stats["retry"] += bool(report["retries"])
            stats["with_reason"] += any(h["tier"].startswith("reason_") for h in report["ranking"])
            stats["secondary_conflict"] += report["secondary_conflict"]
            stats["bm25_additions"] += len(view["supplement"]["ids"])
            stats["bm25_paths"] += len(view["supplement"]["paths"])
            stats["direct_paths"] += len(report["paths"])
            if item["vote"]:
                advice[item["vote"]["view"]["outcome"]] += 1
                advice["tokens"] += item["vote"]["raw"]["tokens"]
                advice["confident"] += view["advice"] is not None
            reasons.update(c["blocked"])
            if truth(before) is None:
                stats["open162"] += 1
                flags = audit["signals"][:]
                if view["supplement"]["missing"]:
                    flags.append("missing_explicit_reference")
                failures.update(flags)
            else:
                stats["confirmed162"] += 1
                stats["reviewed_pattern"] += audit["reviewed_pattern"]
                submitted.update(audit["methods"])
                flags = []
            diagnostic.append(
                dict(
                    label=c["label"],
                    open162=truth(before) is None,
                    flags=flags,
                    blocked=c["blocked"],
                    resolved=truth(c) is not None,
                )
            )
        queue.append(dict(question=i, claims=diagnostic))
    return dict(
        stats=stats,
        signals=failures,
        blocked=reasons,
        methods=submitted,
        advice=advice,
        audit=digest(queue),
        queue=queue,
    )


def replay(a, y):
    b, base, control, jury, graph = setup(a, y)
    readings = gather(b, base, control, jury, graph, previous=read(a.out / f"readings{y%100}"))
    books = [(read(Path(f)), d, k) for f, d, k in a.commentary or []]
    sources = audit(graph.books, books, control)
    backstop = Backstop(graph)
    rs = [
        review_row(*parts, backstop)
        for parts in zip(
            b["rows"], base["records"], control["records"], readings["records"], strict=True
        )
    ]
    return dict(
        year=y,
        version=VERSION,
        day=graph.day,
        batch=digest(b),
        baseline=digest(control),
        code=fingerprint(),
        model=readings["model"],
        requests=readings["requests"],
        readings=digest(readings),
        inventory=readings["inventory"],
        textbook=sources,
        diagnostics=aggregate(rs, readings, control),
        records=rs,
    )


def freeze(r):
    if not r["records"] or any(set(row["arms"]) != set(ARMS) for row in r["records"]):
        raise ValueError("incomplete comparison")
    return {
        k: v for k, v in r.items() if k not in ("records", "diagnostics", "inventory", "textbook")
    } | dict(
        result=digest(r),
        questions=len(r["records"]),
        predictions={k: digest([row["arms"][k] for row in r["records"]]) for k in ARMS},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("replay", "verify"))
    a = arguments(p)
    for year in prior.YEARS:
        r = replay(a, year)
        print(r["diagnostics"]["stats"], flush=True)
        for name, value in (("experiment", r), ("freeze", freeze(r))):
            path = a.out / f"{name}{year%100}"
            if a.mode == "verify":
                if digest(read(path)) != digest(value):
                    raise ValueError("changed review")
                print("verified", path.name, digest(value), flush=True)
            else:
                save(path, value)
