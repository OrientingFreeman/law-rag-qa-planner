"""366. Integrate signed matches, then inspect the prior unmatched cohort."""

import argparse
from pathlib import Path
from hashlib import sha256
from . import freeze_port360 as old
from .freeze_port360 import (
    core,
    DAYS,
    span,
    digest,
    persist,
    private,
    build,
    paper,
    projection_groups,
)
from law_rag.reasoning.match366_index import Matcher, controls
from law_rag.reasoning.match366_language import parse
from law_rag.reasoning.port360_calendar import stamp

LOCK = span.DATA / "exam_match366_lock.json"
ARMS = ("full", "reduced", "augmented", "standalone")
AUDITS = {
    2014: "a1200d87ebf77eb123b4674b5642aef28719b8cab3ff5f6e0ec47e86ce359974",
    2019: "ed872b97e2916d3d7ec57ee10378504034d6530d909fea2faa52adc705437b85",
    2020: "3065095e19d684e59cc483c1ffe2a96718d5affcbdfe60fcc90fbee7bb52372f",
}


def code():
    root = Path(__file__).resolve().parents[1]
    files = [
        Path(__file__),
        root / "tools/audit_match366.py",
        *(root / "law_rag/reasoning").glob("match366_*.py"),
    ]
    return digest(
        [old.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}]
    )


class Engine(old.DatedEngine):
    def __init__(self, index, arm):
        if arm not in ARMS:
            raise ValueError("unknown arm")
        super().__init__(index, span.MASK if arm in ("reduced", "augmented") else ())
        self.arm = arm

    def search(self, q):
        paths, log = super().search(q)
        if log["automatic"] == "disputed":
            return paths, log
        added = self.registry.aligned(q)
        if self.arm == "reduced":
            added = [p for p in added if p["method"] == "aligned_single"]
        return [*paths, *added], dict(log, aligned=len(added))


def diagnose(root, year, groups, idx, prior, records):
    audit = core.checked(root / "match366" / f"audit{year}", AUDITS[year])
    if audit["packet"] != prior["channels"] or audit["year"] != year:
        raise ValueError("different retrieval")
    missed = {r["claim"]: r for r in audit["records"]}
    results = []
    queries = (q for _, g in groups for _, _, q in g)
    for q, before, after in zip(
        queries,
        span.flatten(prior["records"]["full"]),
        span.flatten(records["full"]),
        strict=True,
    ):
        if (
            before["claim"] != after["claim"]
            or q.key != before["query"]
            or q.key != after["query"]
        ):
            raise ValueError("changed claim")
        paths = idx.aligned(q)
        challenges = controls(idx, q, paths)
        if not all(c["ok"] for c in challenges):
            raise ValueError("failed semantic controls")
        row = missed.pop(before["claim"], None)
        report = None
        if row:
            if row["query"] != q.key or not row["hits"]:
                raise ValueError("different cohort")
            best = max(row["hits"], key=lambda x: x["dice"])
            keys = {
                h["source"] if h["id"].startswith("p") else h["id"] for h in row["hits"]
            }
            verified = {p["ids"][0] for p in paths}
            report = dict(
                dice=best["dice"],
                eligible=best["eligible"],
                available=any(h["eligible"] for h in row["hits"]),
                matched=bool(verified & keys),
                wide_only=bool(verified - keys),
                differences=best["differences"],
                parsed=bool(parse(q.text)),
            )
        results.append(
            dict(
                claim=after["claim"],
                audit=report,
                controls=challenges,
                matches=[dict(method=p["method"], proof=digest(p)) for p in paths],
            )
        )
    if missed or len(audit["records"]) != sum(bool(r["audit"]) for r in results):
        raise ValueError("incomplete cohort")
    return results


def evaluate(pool, root, year, idx, info, backwards):
    target = root / "match366" / ("reverse" if backwards else "normal")
    private(target)
    rows = paper(pool, root, year)
    groups = list(projection_groups(rows, DAYS[year]))
    # Only pin the prior input digests here. No prior decisions enter search.
    previous = core.checked(
        root / "port/normal" / f"port{year}",
        core.read(old.LOCK)["predictions"][str(year)],
    )
    packet = core.checked(root / "port" / f"channels{year}", previous["channels"])
    if (
        previous["code"] != old.code()
        or previous["paper"] != digest(rows)
        or stamp(idx.book, idx.book.current) != packet["info"]
        or info != previous["info"]
    ):
        raise ValueError("different baseline")
    records = {}
    for name in (reversed(ARMS) if backwards else ARMS):
        app = Engine(idx, name)
        records[name] = old.evaluate(
            groups, app, None if name == "standalone" else packet["answers"]
        )
    results = diagnose(root, year, groups, idx, previous, records)
    persist(
        target / f"match{year}",
        dict(
            year=year,
            records=records,
            code=code(),
            prior=digest(previous),
            paper=digest(rows),
            results=results,
        ),
    )


def freeze(root):
    folder = root / "match366"
    pins = {}
    for y in DAYS:
        name = f"match{y}"
        a, b = folder / "normal" / name, folder / "reverse" / name
        row = core.read(a)
        if (
            a.samefile(b)
            or a.read_bytes() != b.read_bytes()
            or row["code"] != code()
            or row["year"] != y
            or row["prior"] != core.read(old.LOCK)["predictions"][str(y)]
            or set(row["records"]) != set(ARMS)
        ):
            raise ValueError("invalid replay")
        pins[str(y)] = digest(row)
    persist(
        folder / "lock366",
        dict(
            version=366,
            code=code(),
            role="diagnostic",
            prior=digest(core.read(old.LOCK)),
            predictions=pins,
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("folder", "pool", "root"):
        p.add_argument(n, type=Path)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--year", type=int, choices=DAYS)
    mode.add_argument("--freeze", action="store_true")
    p.add_argument("--backwards", action="store_true")
    args = p.parse_args()
    if args.freeze:
        freeze(args.root)
    else:
        index, info = build(
            args.folder, args.pool, args.root, DAYS[args.year], Matcher, args.backwards
        )
        evaluate(args.pool, args.root, args.year, index, info, args.backwards)
