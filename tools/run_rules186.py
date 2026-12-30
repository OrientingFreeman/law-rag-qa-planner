"""Answer-free replay. Only hashes and counts are suitable for publication."""

from pathlib import Path
from hashlib import sha256
import argparse

from .prepare_rebuttal import original_rows
from .run_rebuttal181 import (
    POOL,
    LAW_PIN,
    DATA,
    prior,
    load_pool,
    load_cache,
    digest,
    read,
    persist,
    assertions,
    layout_for,
    complete,
    validate,
    CounterSearch,
    decide,
    stress,
    version,
)
from law_rag.reasoning.rule_frame import frame
from law_rag.reasoning.rule_sources import inventory
from law_rag.reasoning.rule_graph import Authorities
from law_rag.reasoning.rule_registry import Registry

INVENTORY = "70406b4ca4f071b793642d14ec701b0968b9d43b7d10457a579a4c130a5bf065"
LOCK = DATA / "exam_rules186_lock.json"


def code():
    root = Path(__file__).resolve().parents[1]
    files = list((root / "law_rag/reasoning").glob("rule_*.py")) + [
        Path(__file__),
        root / "tools/score_rules186.py",
    ]
    return digest([version(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def extend(batch, old, registry):
    if digest(batch) != old["batch"] or validate(batch) != registry.graph.day:
        raise ValueError("wrong baseline")
    stream = iter(assertions(batch))
    records = []
    for row, rec in zip(batch["rows"], old["records"], strict=True):
        layout = layout_for(row)
        checks = []
        frames = []
        for label, c, a in zip(layout.labels, rec["checks"], rec["audit"], strict=True):
            tag, data = next(stream)
            if c["claim"] != tag or c["label"] != label:
                raise ValueError("claim substitution")
            text = data["claim"]
            frames.append(frame(text).fingerprint())
            checks.append(registry.extend(text, c, a))
        relative = layout.kind == "single" and "가장" in row[0]
        records.append(
            dict(rec, checks=checks, frames=frames, answer=complete(layout, checks, relative))
        )
    if next(stream, None) is not None:
        raise ValueError("unprocessed claim")
    return dict(old, records=records, baseline=digest(old), registry=registry.summary())


def replay(folder, prior_dir, out, refresh=False):
    if any((p / ".git").exists() for p in (out.resolve(), *out.resolve().parents)):
        raise ValueError("use private storage outside the repository")
    out.mkdir(exist_ok=True, parents=True)
    pool = load_pool(prior_dir)
    laws = load_cache(folder / "laws", LAW_PIN)
    cache = out / "opinions"
    if refresh or not cache.exists():
        inv = inventory(original_rows(folder / "parquet"), pool["cases"])
        if digest(inv) != INVENTORY:
            raise ValueError("different court corpus")
        persist(cache, inv)
    inv = read(cache)
    if digest(inv) != INVENTORY:
        raise ValueError("changed opinion links")
    prior_lock = read(DATA / "exam_rebuttal181_lock.json")
    if (version(), POOL, LAW_PIN) != (prior_lock["code"], prior_lock["pool"], prior_lock["laws"]):
        raise ValueError("changed comparator")
    lock = dict(
        version=186,
        role="development_isolated",
        pool=POOL,
        laws=LAW_PIN,
        inventory=INVENTORY,
        code=code(),
        documents=len(inv["documents"]),
        anchors=len(inv["anchors"]),
        segments=inv["counts"],
        commentary_sources=0,
        predictions={},
    )
    for y in prior.YEARS:
        batch = read(prior_dir / str(y))
        if batch["year"] != y:
            raise ValueError("wrong year")
        day = validate(batch)
        graph = Authorities(day, laws, pool["cases"], pool["warnings"], inv)
        before = out / f"baseline{y}"
        if refresh or not before.exists():
            index = CounterSearch(graph.units.values(), day)
            old = decide(batch, index)
            if y == max(prior.YEARS):
                old["controls"] = stress(index)
            persist(before, old)
        old = read(before)
        if digest(old) != prior_lock["predictions"][str(y)]:
            raise ValueError("181 mismatch")
        registry = Registry(graph)
        persist(out / f"registry{y}", registry.snapshot())
        result = extend(batch, old, registry)
        persist(out / f"rules{y}", result)
        lock["predictions"][str(y)] = digest(result)
        print(y, result["registry"])
    persist(out / "lock186", lock)
    return lock


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("folder", "prior_dir", "out"):
        p.add_argument(arg, type=Path)
    p.add_argument("--refresh", action="store_true")
    a = p.parse_args()
    print(digest(replay(a.folder, a.prior_dir, a.out, a.refresh)))
