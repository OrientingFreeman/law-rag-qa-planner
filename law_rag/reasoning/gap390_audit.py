"""385. Track retrieval separately from authority screening and entailment."""

from collections import Counter
from .exam_live import digest


def summarize(rows):
    if len({r["claim"] for r in rows}) != len(rows):
        raise ValueError("duplicate claim")
    group = [r for r in rows if r["target"]]
    return dict(
        claims=len(rows),
        target=len(group),
        ranked_before=sum(r["legacy"] for r in group),
        ranked_after=sum(r["candidates"] > 0 for r in group),
        stages=Counter(r["stage"] for r in group),
        best_candidate=Counter(r["best"] for r in group),
        screens=Counter(s for r in group for s in r["screens"]),
        methods=Counter(m for r in rows for m in r["methods"]),
        controls=sum(r["controls"] for r in rows),
    )


def diagnostic(old, ranked, checks, methods, controls):
    if len(ranked) != len(checks):
        raise ValueError("unexamined candidate")
    # An eligible source can still fail to express the requested proposition.
    # A topical hit alone does not establish that the relevant authority exists.
    stage = (
        "proved"
        if methods
        else (
            "no_anchor"
            if not ranked
            else "alignment" if "comparable" in checks else "source_gate"
        )
    )
    return dict(
        claim=old["claim"],
        target=old["target"] and old["formula"] and old["state"] == "missing",
        stage=stage,
        candidates=len(ranked),
        legacy=any(h.legacy for h in ranked),
        best=checks[0] if checks else "none",
        screens=checks,
        manifest=digest([(h.key, h.score, h.legacy, h.stamp) for h in ranked]),
        methods=methods,
        controls=controls,
    )
