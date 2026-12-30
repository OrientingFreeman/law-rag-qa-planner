"""First observable obstacle, not a guessed gold label or a causal attribution."""

from collections import Counter
from .exam_live import digest
from .exam_independent import truth
from .rule_frame import frame


def inspect(tag, data, check, search, expansion):
    text = data["claim"]
    if (
        tag != check["claim"]
        or tag != search["claim_id"]
        or search["text_hash"] != digest(text)
        or (expansion and (expansion["claim"] != tag or expansion["query"] != digest(text)))
    ):
        raise ValueError("detached diagnostic")
    if truth(check) is not None:
        return
    p = frame(text)
    held = bool(
        check.get("review")
        or check["state"] == "CONFLICT"
        or search["blocked"]
        or search["proposal"]
    )
    candidates = [c for c in search["candidates"] if c["eligible"]]
    nearest = min(candidates, key=lambda c: len(c["differences"]), default=None)
    axes = set(nearest["differences"]) if nearest else set()
    expanded = expansion["sources"][-1] if expansion else []
    if held:
        reason = "review"
    elif not expanded and not search["candidates"]:
        reason = "retrieval"
    elif not candidates:
        reason = "authority"
    elif axes.intersection({"exception", "condition", "time", "period", "scope"}):
        reason = "scope"
    elif data["context"] or axes.intersection({"actor", "object", "causation"}):
        reason = "subsumption"
    elif axes.intersection({"modality", "effect"}):
        reason = "meaning"
    else:
        reason = "unresolved"
    return dict(
        claim=tag,
        text=digest(text),
        frame=p.fingerprint(),
        reason=reason,
        held=held,
        axes=sorted(axes),
        nearest=nearest and nearest["id"],
        expanded=len(expanded),
        eligible=len(candidates),
        context=bool(data["context"]),
        conditional=bool(p.requirement),
        exception=bool(p.exception),
    )


def summarize(reports, expected):
    if len(reports) != expected or len({r["claim"] for r in reports}) != expected:
        raise ValueError("incomplete diagnostic")
    return dict(
        total=expected,
        reasons=Counter(r["reason"] for r in reports),
        axes=Counter(a for r in reports for a in r["axes"]),
        features={
            key: sum(bool(r[key]) for r in reports)
            for key in ("context", "conditional", "exception", "held")
        },
    )
