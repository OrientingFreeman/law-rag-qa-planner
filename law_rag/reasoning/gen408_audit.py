"""403. Account for the entire prior abstention cohort, after inference only."""

from collections import Counter, defaultdict
from .dep384_logic import compile_text, digest


def record(q, previous, old, final, group, result, hits, screens, controls):
    state, formula, rows, path = result
    if (
        previous["claim"] != old["claim"]
        or previous["claim"] != final["claim"]
        or previous["query"] != q.key
        or final["query"] != q.key
    ):
        raise ValueError("claim drift")
    if len(hits) != len(screens) or (formula and len(rows) != len(formula.effects)):
        raise ValueError("incomplete audit")
    prior = (
        "scope"
        if q.hold or q.goal or q.topic or q.context
        else (
            "unparsed"
            if not compile_text(q.text)
            else "retrieved" if old["checks"] else "no_hit"
        )
    )
    signed = ("TRUE", "FALSE")
    return dict(
        claim=old["claim"],
        group=group,
        target=previous["state"] not in signed,
        pending=final["state"] not in signed,
        prior=prior,
        state=state,
        manifest=digest([(h.key, h.lane, h.number, h.stamp, h.score) for h in hits]),
        screens=screens,
        atoms=len(rows),
        bound=sum(r[0] == "bound" for r in rows),
        methods=sorted({m for r in rows for m in r[3]}) if path else [],
        controls=controls,
    )


def summarize(rows):
    if len({r["claim"] for r in rows}) != len(rows):
        raise ValueError("duplicate claim")
    groups = defaultdict(list)
    for r in rows:
        groups[r["group"]].append(r)
    target = [r for r in rows if r["target"]]
    return dict(
        claims=len(rows),
        target=len(target),
        before=Counter(r["prior"] for r in target),
        after=Counter(r["state"] for r in target),
        transitions=Counter(r["prior"] + "->" + r["state"] for r in target),
        hits=sum(bool(r["screens"]) for r in target),
        checks=Counter(s for r in target for s in r["screens"]),
        methods=Counter(m for r in target for m in r["methods"]),
        atoms=sum(r["atoms"] for r in target),
        bound=sum(r["bound"] for r in target),
        remaining=Counter(str(sum(r["pending"] for r in g)) for g in groups.values()),
        affected=Counter(
            s
            for g in groups.values()
            for s in sorted({r["state"] for r in g if r["pending"]})
        ),
        newly_confirmed=sum(not r["pending"] for r in target),
        controls=sum(r["controls"] for r in rows),
    )
