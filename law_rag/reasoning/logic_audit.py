"""Explain the input boundary of the frozen 204 parser without using other claims."""

import re

from .exam_live import digest
from .inference_facts import Facts
from .inference_rules import parse

# Offsets point into the original query, even when normalization changes its length.
MARKERS = {
    "reference": r"제\s*\d+\s*(?:조|항|호)|전\s*[항조]|각\s*호|준용|본문|단서",
    "exception": r"다만|불구하고|예외|제외|없는\s*한|특별한\s*사정|경우에도",
    "condition": r"경우|때에|다면|하면|되면|더라도|이상[, ]",
    "alternative": r"또는|거나|아니면",
    "conjunction": r"하고,|하며,|지만|으나,|및 |동시에|또한",
    "quotation": r"[‘’「」“”']",
    "negation": r"않|아니|없|못",
}
NEEDS = {
    "scope": "aligned_guards_and_exceptions",
    "authority": "dated_eligible_source",
    "review": "independent_review",
    "meaning": "effect_and_modality",
    "subsumption": "facts_and_parties",
    "retrieval": "source_search",
    "unresolved": "full_rule",
}


def diagnose(raw, context, prior):
    if prior["text"] != digest(raw):
        raise ValueError("unbound diagnostic")
    query = Facts(context).resolve(raw)
    old = parse(query) if query else ()
    state = "parsed" if old else ("grammar" if query else "context")
    spans = sorted(
        (m.start(), m.end(), kind)
        for kind, pattern in MARKERS.items()
        for m in re.finditer(pattern, raw)
    )
    if state == "grammar" and not spans:
        spans.append((0, len(raw), "unrecognized_predicate"))
    return dict(
        input=digest([raw, context]),
        status=state,
        held=prior["held"],
        needs=NEEDS[prior["reason"]],
        axes=prior["axes"],
        nearest=prior["nearest"],
        markers=spans,
        reference=prior["claim"],
    )
