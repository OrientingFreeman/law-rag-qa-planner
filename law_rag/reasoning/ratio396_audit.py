"""391. Trace only post-inference transitions from the registered source-gate cohort."""

from collections import Counter
from .exam_live import digest


def record(old, hits, results, methods, controls):
    # Never silently swap in a different passage to claim a recovery.
    manifest = digest([(h.key, h.score, h.legacy, h.stamp) for h in hits])
    if manifest != old["manifest"] or len(results) != len(hits):
        raise ValueError("section drift")
    target = old["target"] and old["stage"] == "source_gate"
    state = "bound" if methods else "alignment" if "eligible" in results else "screened"
    return dict(
        claim=old["claim"],
        target=target,
        state=state,
        methods=sorted(methods),
        before=old["screens"],
        after=results,
        controls=controls,
        manifest=manifest,
    )


def summarize(rows):
    if len({r["claim"] for r in rows}) != len(rows):
        raise ValueError("duplicate proposition")
    group = [r for r in rows if r["target"]]
    return dict(
        claims=len(rows),
        target=len(group),
        stages=Counter(r["state"] for r in group),
        candidates=sum(len(r["after"]) for r in group),
        before=Counter(s for r in group for s in r["before"]),
        after=Counter(s for r in group for s in r["after"]),
        transitions=Counter(
            a + "->" + b
            for r in group
            for a, b in zip(r["before"], r["after"], strict=True)
        ),
        methods=Counter(s for r in group for s in r["methods"]),
        controls=sum(r["controls"] for r in rows),
    )
