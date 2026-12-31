"""317. Diagnose the frozen decisions after inference. Never feed these flags back."""

import re
from .align304_apply import claim
from .align304_context import groups
from .align304_sections import Item
from .auto298_frame import ENDS, UNSAFE
from .auto298_text import APPLICATION, normalize
from .transfer292_audit import family

DECIDED = {"TRUE", "FALSE"}


def classify(q):
    if q.context or q.goal or q.topic or q.hold:
        return "scope", next(
            k for k in ("hold", "goal", "context", "topic") if getattr(q, k)
        )
    if claim(q.text):
        return "no_match", "parsed"
    text = normalize(q.text)
    if len(tuple(groups(Item(0, 0, len(q.text), q.text)))) != 1:
        return "parse", "multi"
    if UNSAFE.search(text) or APPLICATION.search(text):
        return "parse", "restricted"
    if not any(text.endswith(end) for end, _, _ in ENDS):
        return "parse", "ending"
    return "parse", "other"


def dependence(full, reduced):
    if full["claim"] != reduced["claim"]:
        raise ValueError("different claim")
    if full["state"] not in DECIDED:
        return "unresolved"
    if reduced["state"] in DECIDED:
        return "retained" if full["state"] == reduced["state"] else "reversed"
    methods = {
        family(p)
        for p in full["proofs"]
        if p["method"] not in ("auto_holding", "aligned_holding")
    }
    removed = methods.intersection(("registered", "specialized"))
    return "+".join(sorted(removed)) or "other"


def audit(q, full, reduced):
    bucket, reason = classify(q)
    return dict(
        query=q.key,
        baseline=bucket,
        detail=reason,
        dependence=dependence(full, reduced),
        unresolved=reduced["state"] not in DECIDED,
        complete=full["state"] in DECIDED,
        nested=bool(re.search("다만|경우|때에|한하여|아니면|없는 한", q.text)),
        quoted=bool(re.search("[‘“「]", q.text)),
    )
