"""Remove proof families, then re-evaluate each full vector. No model or gold labels."""

import argparse
from collections import Counter
from pathlib import Path

from .run_proof175 import (
    DATA,
    PINS,
    prior,
    read,
    freeze,
    persist,
    digest,
    complete,
    truth,
    layout_for,
    reliance,
    fingerprint,
)
from .run_readiness import GENERIC
from law_rag.reasoning.transfer_audit import (
    signature,
    support,
    filtered,
    controls,
    contrast,
    new_reading,
    guard_controls,
)
from law_rag.reasoning.exam_modality import standard

STRICT = GENERIC | {"statutory_relation", "whole_relation", "scope_pair", "explicit_proviso"}
ARMS = (
    "full",
    "no_specialized",
    "no_curated",
    "neither",
    "strict",
    "recurring",
    "strict_recurring",
    "bm25_10",
    "expanded",
)


def keep(name, p, methods, log):
    if name == "full":
        return True
    if name in ("bm25_10", "expanded"):
        hits = log["retrieved"]
        order = hits["ids"] if name == "expanded" else hits["channels"]["bm25"]
        return bool(p["ids"]) and set(p["ids"]) <= set(order)
    if name in ("strict", "recurring", "strict_recurring"):
        return (name == "recurring" or p["method"] in STRICT) and (
            name == "strict" or p["method"] in methods
        )
    # Classify each alternative proof independently, not the whole claim.
    family = reliance(dict(state="TRUE" if p["truth"] else "FALSE", proofs=[p]))
    excluded = {
        "no_specialized": {"specialized"},
        "no_curated": {"curated"},
        "neither": {"curated", "specialized"},
    }
    return family not in excluded[name]


def reference(d, folder, y):
    prior.registered(y)
    b, day = prior.paper(d, y)
    s = str(y % 100)
    r = read(folder / ("experiment" + s))
    packet = read(folder / ("packet" + s))
    cert = read(folder / ("check" + s))
    if (
        digest(b) != r["batch"]
        or day != r["day"]
        or r["code"] != fingerprint()
        or freeze(r) != read(DATA / f"exam_proof175_lock_{y}.json")
        or digest(packet) != r["packet"]
        or digest(cert) != PINS[y]
    ):
        raise ValueError("different development reference")
    return b, r, {v["id"]: v["input"] for v in packet}, cert


def entries(batch, r, packets):
    for i, (row, record) in enumerate(zip(batch["rows"], r["records"], strict=True)):
        layout = layout_for(row)
        if complete(layout, record["checks"], record["relative"]) != record["arms"]["complete175"]:
            raise ValueError("changed reference decision")
        for text, label, c, log in zip(
            layout.claims, layout.labels, record["checks"], record["audit"], strict=True
        ):
            data = packets[log["id"]]
            if (
                c["claim"] != digest([row[0], label, text])
                or digest([c["claim"], data]) != log["id"]
                or log["proofs"] != digest(c["proofs"])
                or log["after"] != c["state"]
            ):
                raise ValueError("unpaired evidence")
            for p in c["proofs"]:
                if [digest(data["sources"][k]["body"]) for k in p["ids"]] != p["hashes"]:
                    raise ValueError("invalid authority binding")
            yield signature(data, c, log["retrieved"]["channels"]["bm25"], (batch["year"], i))


def source_controls(cert, excluded):
    """Manipulate only an explicit final modality in a whole, located, unused holding."""
    seen = set()
    for k, items in sorted(cert["verified"].items()):
        for p in items:
            if (
                p["kind"] != "whole"
                or p["ref"] in seen | excluded
                or p["ref"] in cert["warnings"]
                or p["day"] > cert["day"]
            ):
                continue
            s = standard(p["fragment"])
            if len(s) < 12 or "." in s:
                continue
            for base, yes, no in (
                ("할수있다", "하는것이허용된다", "할수없다"),
                ("할수없다", "하는것이허용되지않는다", "할수있다"),
                ("해야한다", "할의무가있다", "할의무가없다"),
            ):
                if not s.endswith(base):
                    continue
                stem = s[: -len(base)]
                if stem.endswith(("않을", "아니", "못", "않", "없다고", "있다고")):
                    continue
                seen.add(p["ref"])
                yield "restatement", s, stem + yes, True
                yield "reversal", s, stem + no, False
                break


def compare(batch, r, packets, cert, folds):
    results = []
    stats = Counter()
    for row, record in zip(batch["rows"], r["records"], strict=True):
        layout = layout_for(row)
        arms = {k: [] for k in ARMS}
        notes = []
        fresh = []
        for c, log in zip(record["checks"], record["audit"], strict=True):
            fold = next(folds)
            notes.append(fold)
            for name in ARMS:
                arms[name].append(filtered(c, lambda p: keep(name, p, fold["methods"], log)))
            order = log["retrieved"]["channels"]["bm25"]
            view = new_reading(packets[log["id"]], order, cert)
            fresh.append(view["verdict"])
            for signal in ("located", "modal", "conflict"):
                stats["fresh_" + signal] += bool(view[signal])
            stats["fresh_decided"] += view["verdict"] is not None
            if truth(c) is None:
                stats["fresh_open_decided"] += view["verdict"] is not None
                stats["unresolved"] += 1
                stats["signal_" + log["before"]] += 1
                stats["with_located_candidate"] += any(k in cert["verified"] for k in order)
                stats["with_whole_candidate"] += any(
                    p["kind"] == "whole" for k in order for p in cert["verified"].get(k, ())
                )
                stats["conditional"] += c["state"] == "CONDITIONAL"
            else:
                stats["resolved"] += 1
                stats["any_anchor_top5"] += any(
                    k in order[:5] for p in c["proofs"] for k in p["ids"]
                )
        picks = {k: complete(layout, cs, record["relative"]) for k, cs in arms.items()}
        if picks["full"] != record["arms"]["complete175"]:
            raise ValueError("not the frozen verdict")
        results.append(
            dict(
                answers=picks,
                folds=notes,
                fresh=fresh,
                claims={k: [truth(c) for c in cs] for k, cs in arms.items()},
            )
        )
    return dict(year=batch["year"], reference=digest(r), records=results, stats=stats)


def experiment(folder, reference_dir):
    sources = [reference(folder, reference_dir, y) for y in prior.YEARS]
    signatures = [s for b, r, p, _ in sources for s in entries(b, r, p)]
    folds = support(signatures)
    reports = [compare(*args, folds) for args in sources]
    if next(folds, None) is not None:
        raise ValueError("unused split")
    excluded = {x[5:] for r in signatures for x in r["anchors"] if x.startswith("case:")}
    extra = list(source_controls(sources[-1][-1], excluded))
    return dict(
        version=176,
        years=reports,
        synthetic=contrast(controls()),
        guards=guard_controls(),
        located=contrast(extra),
        controls=digest(extra),
        purged_cases=len(excluded),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("folder", "reference_dir", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    out = experiment(a.folder, a.reference_dir)
    persist(a.out / "transfer", out)
    print(out["synthetic"], out["located"])
    for report in out["years"]:
        print(report["year"], report["stats"])
        print(
            {
                name: sum(v is not None for r in report["records"] for v in r["claims"][name])
                for name in ARMS
            }
        )
