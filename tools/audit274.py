"""270. Post-prediction audit only. The search and proof modules never import this file."""

from collections import Counter, defaultdict
from .run_trial268 import LOCK, read, checked, truth, digest


def history(folder, y):
    lock = read(LOCK)
    if y not in (2019, 2020) or lock["version"] != 268 or lock["role"] != "development":
        raise ValueError("unregistered comparison")
    return checked(folder / f"trial{y}", lock["predictions"][str(y)])


def source_set(check):
    return {
        digest((k, h)) for p in check["proofs"] for k, h in zip(p["ids"], p["hashes"], strict=True)
    }


def compare(previous, current):
    if (previous["year"], previous["batch"]) != (current["year"], current["batch"]):
        raise ValueError("different cohort")
    old = {r["claim"]: r["source"] for r in previous["audit"]}
    new = {r["claim"]: r for r in current["audit"]}
    if old.keys() != new.keys():
        raise ValueError("different coverage")
    review = []
    seen = set()
    for a, b, c in zip(
        previous["records"]["268"],
        previous["records"]["independent"],
        current["records"],
        strict=True,
    ):
        for prior, cold, now in zip(a["checks"], b["checks"], c["checks"], strict=True):
            k = prior["claim"]
            if k != cold["claim"] or k != now["claim"] or k in seen:
                raise ValueError("misaligned comparison")
            seen.add(k)
            if truth(prior) is None or truth(cold) is not None:
                continue
            if not source_set(prior):
                raise ValueError("missing historical justification")
            if truth(now) is None:
                status = "unresolved"
            elif truth(now) != truth(prior):
                status = "different"
            else:
                status = "reproved"
            review.append(
                dict(
                    claim=k,
                    reason=old[k]["stop"],
                    status=status,
                    original=sorted({p["method"] for p in prior["proofs"]}),
                    current=sorted({p["method"] for p in now["proofs"]}),
                    before=sorted(source_set(prior)),
                    after=sorted(source_set(now)),
                    shared=bool(source_set(prior) & source_set(now)),
                    decision=new[k]["stop"],
                    routes=new[k]["routes"],
                )
            )
    if seen != old.keys():
        raise ValueError("missing comparison")
    return review


def counts(review):
    data = defaultdict(Counter)
    for r in review:
        for group in ("all", r["reason"]):
            data[group][r["status"]] += 1
            data[group]["count"] += 1
            data[group]["shared_source"] += int(r["shared"])
    return dict(data)
