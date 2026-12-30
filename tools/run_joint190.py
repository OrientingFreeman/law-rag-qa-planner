"""Fuse locked proof vectors, then add source-bound Korean semantic and atom checks."""

from collections import Counter
from pathlib import Path
from hashlib import sha256
import argparse

from . import run_rules186 as prior_run
from .run_rules186 import (
    DATA,
    read,
    persist,
    digest,
    assertions,
    layout_for,
    complete,
    prior,
    validate,
    load_cache,
    LAW_PIN,
    load_pool,
    Authorities,
    INVENTORY,
)
from .run_proof175 import freeze, truth
from .restore_proofs187 import checked
from .probe_joint190 import probe
from law_rag.reasoning.joint_atoms import split
from law_rag.reasoning.joint_proofs import integrate
from law_rag.reasoning.joint_relations import Relations

LOCK = DATA / "exam_joint190_lock.json"
STAGES = (175, 181, 186, 187, 188, 189, 190)


def code():
    root = Path(__file__).resolve().parents[1]
    files = list((root / "law_rag/reasoning").glob("joint_*.py"))
    files.extend(
        root / "tools" / p
        for p in (
            "restore_proofs187.py",
            "run_joint190.py",
            "score_joint190.py",
            "probe_joint190.py",
        )
    )
    return digest([prior_run.code(), {p.name: sha256(p.read_bytes()).hexdigest() for p in files}])


def combine_claim(c, d, audit, text, engine):
    if audit["claim_id"] != c["claim"] or audit["text_hash"] != digest(text):
        raise ValueError("detached search")
    joint = integrate(c, d)
    group = split(text)
    if audit["blocked"] or audit["proposal"] or joint.get("review"):
        held = joint
        if group and not joint.get("review"):
            held = dict(joint, state="UNKNOWN", review=True, atom_hold=True)
        return [joint, joint, held, held], {"held": 1}
    hints = [h["id"] for h in audit["candidates"]]
    paths, log = engine.prove(text, hints)
    if group:
        exact = engine.prove(text, hints, exact=True)[0]
    else:
        exact = [p for p in paths if p["relation"] in ("identical", "equivalent")]

    def enriched(new):
        result = integrate(c, d, new)
        if group and not new:
            # A legacy single-clause path must not complete a recognized compound.
            return dict(result, state="UNKNOWN", review=True, atom_hold=True)
        return result

    eq = joint if group else enriched(exact)
    return [joint, eq, enriched(exact), enriched(paths)], log


def fuse(batch, legacy, base, new, graph):
    if any(r["year"] != batch["year"] or r["batch"] != digest(batch) for r in (legacy, base, new)):
        raise ValueError("mismatched exam")
    if new["baseline"] != digest(base) or graph.day != validate(batch):
        raise ValueError("wrong comparison")
    stream = iter(assertions(batch))
    engine = Relations(graph)
    rows = {str(s): [] for s in STAGES}
    counts = Counter()
    for row, r, a, b in zip(
        batch["rows"], legacy["records"], base["records"], new["records"], strict=True
    ):
        layout = layout_for(row)
        rel = r["relative"]
        if complete(layout, r["checks"], rel) != r["arms"]["complete175"]:
            raise ValueError("changed baseline answer")
        vectors = {s: [] for s in STAGES}
        for label, c, d, e, audit in zip(
            layout.labels, r["checks"], a["checks"], b["checks"], b["audit"], strict=True
        ):
            key, data = next(stream)
            if any(x["label"] != label or x["claim"] != key for x in (c, d, e)):
                raise ValueError("different claim")
            extra, log = combine_claim(c, e, audit, data["claim"], engine)
            counts.update(log)
            for stage, check in zip(STAGES, [c, d, e, *extra], strict=True):
                vectors[stage].append(check)
        for stage, checks in vectors.items():
            answer = complete(layout, checks, rel)
            rows[str(stage)].append(dict(checks=checks, answer=answer))
    if next(stream, None) is not None:
        raise ValueError("claim count mismatch")
    return dict(
        year=batch["year"],
        batch=digest(batch),
        records=rows,
        diagnostics=counts,
        inputs=[digest(x) for x in (legacy, base, new)],
        units=new["units"],
        eligible=new["eligible"],
    )


def replay(folder, pool_dir, proofs, rules, out):
    if any((p / ".git").exists() for p in (out.resolve(), *out.resolve().parents)):
        raise ValueError("use private storage")
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    pool = load_pool(pool_dir)
    laws = load_cache(folder / "laws", LAW_PIN)
    inv = checked(rules / "opinions", INVENTORY)
    previous = read(prior_run.LOCK)
    if previous["code"] != prior_run.code() or previous != read(rules / "lock186"):
        raise ValueError("186 run changed")
    baseline = read(DATA / "exam_rebuttal181_lock.json")
    predictions = {}
    for y in prior.YEARS:
        legacy = read(proofs / f"experiment{y%100}")
        if freeze(legacy) != read(DATA / f"exam_proof175_lock_{y}.json"):
            raise ValueError("175 run changed")
        a = checked(rules / f"baseline{y}", baseline["predictions"][str(y)])
        b = checked(rules / f"rules{y}", previous["predictions"][str(y)])
        checked(rules / f"registry{y}", b["registry"]["manifest"])
        batch = read(pool_dir / str(y))
        graph = Authorities(validate(batch), laws, pool["cases"], pool["warnings"], inv)
        result = fuse(batch, legacy, a, b, graph)
        persist(out / f"joint{y}", result)
        predictions[str(y)] = digest(result)
        print(
            y,
            {
                s: sum(truth(c) is not None for rec in rs for c in rec["checks"])
                for s, rs in result["records"].items()
            },
        )

    controls = probe(laws, "2020-09-26")
    persist(out / "controls190", controls)
    lock = dict(
        version=190, role="development", code=code(), predictions=predictions, controls=controls
    )
    persist(out / "lock190", lock)
    return lock


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool_dir", "proofs", "rules", "out"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    replay(a.folder, a.pool_dir, a.proofs, a.rules, a.out)
