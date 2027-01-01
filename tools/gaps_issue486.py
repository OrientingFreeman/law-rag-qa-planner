"""486. Audit per-leaf searches and distances to fully decided questions after inference."""

from collections import Counter, defaultdict
from dataclasses import asdict
import argparse
import json
from pathlib import Path
from .run_issue486 import DAYS, paper, digest, projection_groups, span
from .score_issue486 import registered
from law_rag.reasoning.issue486_index import read, frame, flags
from law_rag.reasoning.split468_scope import inspect
from law_rag.reasoning.issue486_evidence import doctrine
from law_rag.reasoning.issue486_sources import PIN, APPLIED
from .run_reach480 import previous as ancestor
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.dep384_audit import blockers


def validate_sources(x, linked, ids):
    courts = {u["ref"]: u for u in linked if "document" in u}
    standard = x.action == "standard"
    case_refs = set()
    laws = set()
    interpretation = None
    if x.subject in ("identification", "motive", "objection"):
        case_refs = {"2009도7436"}
        laws = {"cpa.254.3:1", "cpa.327.0:2", "rules.118.2"}
        main = courts.get("2009도7436", {})
        if (
            main.get("opinion") != "majority"
            or main.get("issue") != 1
            or main.get("document") != PIN
            or len(main.get("reasons", ())) != 2
        ):
            raise ValueError("unverified majority")
        if x.subject == "objection":
            case_refs.add("2012도5220")
            application = courts.get("2012도5220", {})
            if (
                application.get("document") != APPLIED
                or len(application.get("reasons", ())) != 3
            ):
                raise ValueError("missing application")
        if any(tuple(u.get("basis", ())) != x.basis for u in courts.values()):
            raise ValueError("different premise")
    elif x.subject == "formula_inputs":
        case_refs = {"2000도3307"}
        laws = {"cpa.307.1", "cpa.323.1"}
        if not standard:
            if courts.get("2000도3307", {}).get("scope") != "prosecution_inputs_only":
                raise ValueError("missing scope")
            case_refs.update(("2000도4946", "2001도2823"))
            laws.add("cpa.308.0")
            interpretation = "charged_element"
    elif x.subject in ("document", "authorship"):
        laws = {"cpa.294.1"}
        if x.subject == "authorship":
            laws.add("cpa.313.1")
        interpretation = "procedural_foundation" if standard else "proponent"
    elif x.subject == "trust":
        case_refs = {"2000도1743"}
    elif x.subject == "forfeiture":
        if standard:
            laws = {
                "criminal.48.1:1",
                "criminal.48.1:2",
                "criminal.48.1:3",
                "criminal.48.2",
                "criminal.48.3",
                "cpa.307.1",
            }
            case_refs = {"91도3346"}
            if not any(
                u.get("scope") == "disposal_context_only" and u.get("history")
                for u in linked
            ):
                raise ValueError("unverified disposal amendment")
        else:
            laws = {"criminal.41.0:9", "criminal.48.2", "criminal.49.0"}
            interpretation = "penalty_scope"
    elif x.subject == "rule":
        laws = {"rules.118.2"}
    else:
        raise ValueError("unknown subject")
    expected = [digest(doctrine(x, interpretation))] if interpretation else []
    if expected != [digest(u) for u in linked if u["id"].startswith("doctrine.")]:
        raise ValueError("misassigned interpretation")
    if (
        not laws <= ids
        or set(courts) != case_refs
        or any(u.get("action") != x.action for u in courts.values())
    ):
        raise ValueError("missing support or different effect")


def signed_leaves(q, f, c):
    if (
        not f
        or c["review"]
        or c["state"] not in ("TRUE", "FALSE")
        or c["stop"] != "proved"
    ):
        raise ValueError("invalid addition")
    proofs = [p for p in c["proofs"] if p["method"] == "issue_" + f.kind]
    if len(proofs) != 1:
        raise ValueError("missing new proof")
    proof = proofs[0]
    validate(q, proof)
    units = proof["trace"]
    evidence = {digest(u): u for u in units}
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
    for x in f.effects:
        linked = [evidence[k] for k in trace[digest(asdict(x))]["evidence"]]
        ids = {u["id"] for u in linked}
        validate_sources(x, linked, ids)
    return Counter(
        expected[k] + (".true" if t["value"] else ".false") for k, t in trace.items()
    )


def transitions(before, after, size):
    """Track actual pending counts for the same question in both runs."""
    counts = Counter()
    for rows in (before, after):
        groups = {row["group"] for row in rows}
        if groups != set(range(size)):
            raise ValueError("incomplete question set")
    for a, b in zip(before, after, strict=True):
        if (a["claim"], a["group"]) != (b["claim"], b["group"]):
            raise ValueError("reassigned claim")
    old, new = (
        Counter(row["group"] for row in rows if row["pending"])
        for rows in (before, after)
    )
    for group in range(size):
        counts[f"{old[group]}->{new[group]}"] += 1
    return counts


def dependencies(f, proofs):
    """Identify new sole proofs that rely on an explicit interpretive step."""
    if len(proofs) != 1:
        return set()
    tags = set()
    if any(u["id"].startswith("doctrine.") for u in proofs[0]["trace"]):
        tags.add("secondary")
    if f.kind == "motive" or (
        f.kind == "objection" and "continued" in f.effects[0].basis
    ):
        tags.add("implicit_premise")
    return tags


def sensitivity(size, pending, risks):
    # Remove whole propositions, never infer a missing sign. This is
    # coverage on the fixed replay, not a rerun of a different solver.
    return {
        name: dict(
            withheld_claims=len(groups),
            completed=size - len(set(pending).union(groups)),
        )
        for name, groups in risks.items()
    }


def analyze(rows, run, prior, base):
    if digest(base) != prior["prior"]:
        raise ValueError("different original cohort")
    if digest(prior) != run["prior"]:
        raise ValueError("different prior")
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
    before = Counter(r["group"] for r in prior["audit"] if r["pending"])
    cohort = Counter()
    unclosed = Counter()
    dependency = Counter()
    sole = defaultdict(set)
    required = defaultdict(set)
    subjects = Counter()
    risks = {"secondary": [], "implicit_premise": [], "either": []}

    for (n, k, q), row, old, first, c in zip(
        queries,
        run["audit"],
        prior["audit"],
        base["audit"],
        span.flatten(run["records"]["full"]),
        strict=True,
    ):
        if (
            old["claim"] != k
            or old["pending"] != row["target"]
            or old["structure"] != row["structure"]
            or old["markers"] != row["markers"]
        ):
            raise ValueError("baseline drift")
        sc = inspect(q.text)
        if (
            first["claim"] != k
            or first["pending"] != old["target"]
            or list(sc.cues) != list(row["exclusions"])
            or sc.stop != row["blocked_by"]
        ):
            raise ValueError("changed exposure")
        if old["pending"]:
            outcome = "pending" if row["pending"] else "proved"
            cohort[f"{before[n]}.{outcome}"] += 1
            if row["pending"] and before[n] <= 2:
                unclosed[
                    old["state"] + "." + str(old["reading"] or old["baseline"])
                ] += 1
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
                        unparsed.update(sc.cues)
                        if sc.stop:
                            unparsed[sc.stop] += 1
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
                subjects[".".join((x.subject, x.action, a["state"]))] += 1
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
            dependency[f.kind] += 1
            tags = dependencies(f, c["proofs"])
            if tags:
                risks["either"].append(n)
                for tag in tags:
                    risks[tag].append(n)
            if len(c["proofs"]) == 1:
                sole[f.kind].add(n)
                required[n].add(f.kind)
            changed.add(n)
    return dict(
        questions=len(groups),
        question_transitions=transitions(prior["audit"], run["audit"], len(groups)),
        pending_questions=len(pending),
        pending_claims=sum(stages.values()),
        pending_by_category=stages,
        condition_features=Counter(
            m for row in run["audit"] if row["target"] for m in row["features"]
        ),
        condition_cohort=conditions,
        prior_distance_by_claim=cohort,
        prior_near_still_pending=unclosed,
        added_by_reading=dependency,
        without_new_interpretations=sensitivity(len(groups), pending, risks),
        required_together=Counter(
            "+".join(sorted(kinds)) for n, kinds in required.items() if n not in pending
        ),
        nearest_remaining=Counter(
            "+".join(sorted(v))
            for v in pending.values()
            if len(v) == min(map(len, pending.values()))
        ),
        # Static sensitivity only. Do not rerun a solver or infer a missing sign.
        completed_requiring_sole_proof={
            kind: len(groups_with_proof.difference(pending))
            for kind, groups_with_proof in sole.items()
        },
        checked_subjects=subjects,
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
        str(r["year"]): analyze(
            paper(pool, root, r["year"]), r, prior, ancestor(root, r["year"])
        )
        for prior, r in registered(root, mode)
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pool", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("mode", choices=("normal", "reverse"))
    print(json.dumps(report(**vars(p.parse_args())), indent=2, sort_keys=True))
