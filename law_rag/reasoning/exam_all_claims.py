"""Full-vector decision policy. No option may supply a missing proposition."""

from .exam_independent import truth
from .exam_live import digest


def complete(layout, checks, relative=False):
    if (
        not checks
        or len(checks) != len(layout.claims)
        or tuple(c["label"] for c in checks) != layout.labels
    ):
        raise ValueError("invalid claim order")
    values = []
    for c in checks:
        v = truth(c)
        if v is None or not c["proofs"] or c.get("review"):
            return None
        for p in c["proofs"]:
            if (
                p["truth"] is not v
                or not (
                    p.get("ids")
                    or (p.get("method") == "explicit_clock" and len(set(p.get("facts", []))) == 2)
                )
                or [t["id"] for t in p.get("trace", [])] != p.get("ids")
                or not all(p.get("hashes", []))
                or len(p.get("ids", [])) != len(p.get("hashes", []))
            ):
                return None
        values.append(v)
    if relative or len(layout.patterns) != 4:
        return None
    expected = sum(values) if layout.kind == "count" else tuple(values)
    matches = [i for i, p in enumerate(layout.patterns, 1) if p == expected]
    return matches[0] if len(matches) == 1 else None


def diagnose(check, old, ranked, context):
    """Observable bottlenecks, not ground-truth relevance or proof of absence."""
    methods = sorted({p["method"] for p in check["proofs"]})
    old_ids = [h["id"] for h in old["ranking"]]
    potential = [h for h in ranked if h["quality"] >= 0.24]
    reviewed = [h for h in potential if h["eligible"]]
    flags = []
    if not potential:
        flags.append("no_close_candidate")
    elif not reviewed:
        flags.append("review_only")
    else:
        if reviewed[0]["id"] not in old_ids:
            flags.append("outside_prior_top8")
        elif reviewed[0]["id"] not in old_ids[:3]:
            flags.append("prior_below_three")
        if all(h["mismatch"] for h in reviewed):
            flags.append("scope_gap")
    if context:
        flags.append("needs_application")
    if not any(h["opposed"] for h in potential):
        flags.append("no_explicit_counter")
    if any(not h["whole"] for h in potential):
        flags.append("partial_source")
    if check["state"] == "CONDITIONAL":
        flags.append("unresolved_condition")
    return dict(
        claim=check["claim"],
        state=check["state"],
        methods=methods,
        reviewed_pattern=any(m.startswith(("reviewed_", "opinion_")) for m in methods),
        signals=flags,
        prior=digest(old_ids),
        current=digest([h["id"] for h in ranked]),
    )
