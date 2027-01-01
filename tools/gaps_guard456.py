"""456. Audit per-leaf searches and distances to fully decided questions after inference."""

from collections import Counter, defaultdict
from dataclasses import asdict
import argparse
import json
from pathlib import Path
from .run_guard456 import DAYS, paper, digest, projection_groups, span
from .score_guard456 import registered
from law_rag.reasoning.guard456_index import read, frame, flags
from law_rag.reasoning.guard456_logic import ENDINGS, UNSAFE
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.dep384_audit import blockers


def signed_leaves(q, f, c):
    if (
        not f
        or c["review"]
        or c["state"] not in ("TRUE", "FALSE")
        or c["stop"] != "proved"
    ):
        raise ValueError("invalid addition")
    proofs = [p for p in c["proofs"] if p["method"] == "guard_" + f.kind]
    if len(proofs) != 1:
        raise ValueError("missing new proof")
    proof = proofs[0]
    validate(q, proof)
    trace = proof["derivation"]["trace"]
    expected = {digest(asdict(x)): x.action for x in f.effects}
    if (
        proof["reading"] != f.stamp
        or proof["request"] != q.key
        or proof["truth"] != (c["state"] == "TRUE")
        or set(trace) != set(expected)
        or len(trace) != len(f.effects)
    ):
        raise ValueError("detached addition")
    return Counter(
        expected[k] + (".true" if t["value"] else ".false") for k, t in trace.items()
    )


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
    outcomes = Counter()
    signed = Counter()
    evidence = Counter()
    requests = Counter()
    conditions = Counter()
    stopped = Counter()
    unparsed = Counter()
    endings = tuple(t for pair in ENDINGS.values() for t in pair) + (
        "해야한다",
        "할수는없다",
        "지아니한다",
    )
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
        structure = frame(q.text)
        if row["structure"] != (
            digest(asdict(structure)) if structure else None
        ) or list(flags(structure)) != list(row["features"]):
            raise ValueError("changed premise audit")
        if row["target"] and "condition" in row["markers"]:
            conditions["total"] += 1
            if structure:
                conditions["segmented"] += 1
            if f:
                conditions["parsed"] += 1
            if row["pending"]:
                reason = row["state"]
                if not f and reason != "scope":
                    reason = "no_effect" if structure else "no_frame"
                    if structure:
                        # Descriptive cues can overlap and are never used for inference.
                        unparsed.update(flags(structure))
                        if UNSAFE.search(structure.reconstructed):
                            unparsed["excluded_expression"] += 1
                        if not structure.tail.endswith(endings):
                            unparsed["other_ending"] += 1
                        if "거증책임" in structure.tail:
                            unparsed["proof_burden"] += 1
                        if "보강증거" in structure.tail:
                            unparsed["corroboration"] += 1
                stopped[reason] += 1
            else:
                conditions["confirmed"] += 1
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
                or a["role"] != x.action
                or not a["search"]
            ):
                raise ValueError("unbound leaf")
            if row["target"]:
                role = x.action
                outcomes[role + "." + a["state"]] += 1
                requests[role] += a["candidates"]
                evidence.update(a["checks"])
        if row["pending"] and row["state"] == "proved":
            held[str(row["reading"]) + "." + str(c.get("stop"))] += 1
        if row["pending"]:
            stage = f.kind if f else row["baseline"]
            pending[n].append(stage)
            stages[stage] += 1
            markers[n].extend(blockers(q.text))
        elif row["target"]:
            signed.update(signed_leaves(q, f, c))
            changed.add(n)
    return dict(
        questions=len(groups),
        pending_questions=len(pending),
        pending_claims=sum(stages.values()),
        pending_by_category=stages,
        condition_features=Counter(
            m for row in run["audit"] if row["target"] for m in row["features"]
        ),
        condition_cohort=conditions,
        condition_stops=stopped,
        unparsed_condition_features=unparsed,
        pending_markers=Counter(
            m for row in run["audit"] if row["pending"] for m in set(row["markers"])
        ),
        held_after_proof=held,
        added_signed_leaves=signed,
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
