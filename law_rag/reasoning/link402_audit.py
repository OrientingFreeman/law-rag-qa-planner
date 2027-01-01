"""397. Revisit the two outstanding screens without changing candidate membership."""

from collections import Counter
from .exam_live import digest

TRACK = {"citation_scope", "no_crosscheck"}


def record(old, hits, checks, methods, controls):
    manifest = digest([(h.key, h.score, h.legacy, h.stamp) for h in hits])
    if manifest != old["manifest"] or len(hits) != len(checks):
        raise ValueError("different retrieval")
    transitions = [
        (a, b)
        for a, b in zip(old["after"], checks, strict=True)
        if old["target"] and a in TRACK
    ]
    return dict(
        claim=old["claim"],
        prior=old["state"],
        target=bool(transitions),
        transitions=transitions,
        methods=sorted(methods),
        controls=controls,
        manifest=manifest,
        checks=checks,
    )


def summarize(rows):
    if len({r["claim"] for r in rows}) != len(rows):
        raise ValueError("duplicate claim")
    group = [r for r in rows if r["target"]]
    moves = [(a, b) for r in group for a, b in r["transitions"]]
    return dict(
        claims=len(rows),
        target=len(group),
        candidates=len(moves),
        before=Counter(a for a, _ in moves),
        after=Counter(b for _, b in moves),
        transitions=Counter(a + "->" + b for a, b in moves),
        newly_supported=sum(
            r["prior"] == "screened" and bool(r["methods"]) for r in group
        ),
        methods=Counter(m for r in group for m in r["methods"]),
        controls=sum(r["controls"] for r in rows),
    )
