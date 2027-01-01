"""444. Audit per-leaf searches and distances to fully decided questions after inference."""

from collections import Counter, defaultdict
from dataclasses import asdict
import argparse
import json
from pathlib import Path
from .run_review444 import DAYS, paper, digest, projection_groups, span
from .score_review444 import registered
from law_rag.reasoning.review444_index import read
from law_rag.reasoning.effect438_remedy import read as remedy
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.dep384_audit import blockers


def analyze(rows, run):
    if digest(rows) != run["paper"]:
        raise ValueError("different paper")
    groups = list(projection_groups(rows, DAYS[run["year"]]))
    queries = ((n, k, q) for n, (_, g) in enumerate(groups) for _, k, q in g)
    pending = defaultdict(list)
    markers = defaultdict(list)
    changed = set()
    stages = Counter()
    held = Counter()
    recovered = Counter()
    outcomes = Counter()
    evidence = Counter()
    requests = Counter()
    for (n, k, q), row, c in zip(
        queries, run["audit"], span.flatten(run["records"]["full"]), strict=True
    ):
        if (
            (n, k, q.key) != (row["group"], row["claim"], c["query"])
            or k != c["claim"]
            or row["pending"] != (c["state"] not in ("TRUE", "FALSE"))
        ):
            raise ValueError("unbound claim")
        f = None if q.hold or q.topic or q.goal or q.context else read(q.text)
        atoms = f.effects if f else ()
        checks = row["leaf_checks"]
        if (
            row["atoms"] != len(atoms)
            or row["reading"] != (f.kind if f else None)
            or row["bound"] != sum(a["state"] == "bound" for a in checks)
        ):
            raise ValueError("changed decomposition")
        for x, a in zip(atoms, checks, strict=True):
            if (
                a["leaf"] != digest(asdict(x))
                or sum(a["checks"].values()) != a["candidates"]
                or a["role"] != (x.role if hasattr(x, "role") else x.action)
                or not a["search"]
            ):
                raise ValueError("unbound leaf")
            if row["target"]:
                role = x.role if hasattr(x, "role") else x.action
                outcomes[role + "." + a["state"]] += 1
                requests[role] += a["candidates"]
                evidence.update(a["checks"])
        if row["review_recovered"]:
            if (
                row["pending"]
                or not row["target"]
                or c["review"]
                or row["prior"] != "proved"
                or c["stop"] != "proved"
            ):
                raise ValueError("invalid clearance")
            finding = remedy(q.text)
            if not finding or finding.kind != "stay" or len(c["proofs"]) != 1:
                raise ValueError("unexpected clearance")
            proof = c["proofs"][0]
            validate(q, proof)
            if (
                proof["method"] != "effect_stay"
                or proof["reading"] != finding.stamp
                or proof["truth"] != (c["state"] == "TRUE")
                or set(proof["derivation"]["trace"])
                != {digest(asdict(x)) for x in finding.effects}
            ):
                raise ValueError("changed clearance")
            recovered[finding.kind] += 1
        if row["pending"] and row["state"] == "proved":
            held[str(row["reading"]) + "." + str(c.get("stop"))] += 1
        if row["pending"]:
            stage = f.kind if f else row["baseline"]
            pending[n].append(stage)
            stages[stage] += 1
            markers[n].extend(blockers(q.text))
        elif row["target"]:
            changed.add(n)
    return dict(
        questions=len(groups),
        pending_questions=len(pending),
        pending_claims=sum(stages.values()),
        pending_by_category=stages,
        held_after_proof=held,
        recovered_review=recovered,
        leaf_outcomes=outcomes,
        leaf_candidates=requests,
        leaf_screens=evidence,
        remaining_in_improved_questions=Counter(
            str(len(pending.get(n, ()))) for n in changed
        ),
        near_complete=Counter(
            "+".join(sorted(v)) for v in pending.values() if len(v) <= 2
        ),
        near_markers=Counter(
            m for n, v in pending.items() if len(v) <= 2 for m in set(markers[n])
        ),
        distance=Counter(str(len(pending.get(n, ()))) for n in range(len(groups))),
    )


def report(pool, root, mode):
    return {
        str(r["year"]): analyze(paper(pool, root, r["year"]), r)
        for _, r in registered(root, mode)
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pool", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("mode", choices=("normal", "reverse"))
    print(json.dumps(report(**vars(p.parse_args())), indent=2, sort_keys=True))
