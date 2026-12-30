"""Post-grading observations. Several signals can coexist; none establish causation."""

from .exam_independent import truth


def implied_labels(row, layout, key):
    if type(key) is not int or not 1 <= key <= 4:
        raise ValueError("invalid key")
    if not layout.patterns or layout.kind == "count" or "가장" in row[0].partition("?")[0]:
        return [None] * len(layout.claims)
    return list(layout.patterns[key - 1])


def diagnose(record, labels, key):
    arms = record["arms"]
    if arms["integrated"] == key:
        return []
    flags = set()
    if arms["rag"] != key and arms["direct"] == key:
        flags.add("retrieval_regression")
    if arms["rag"] == key or arms["stage115"] == key or arms["rules"] == key:
        flags.add("selection_regression")
    if arms["integrated"] is None:
        flags.add("abstained")
    if record["kind"] in ("matrix", "group", "count"):
        flags.add("combination_review")
    if record["kind"] == "context" or record["shared"]:
        flags.add("fact_application_review")
    for check, expected in zip(record["checks"], labels, strict=True):
        if check["state"] == "CONFLICT":
            flags.add("conflicting_proofs")
        if truth(check) is not None:
            if expected is not None and truth(check) != expected:
                flags.add("rule_disagrees_with_implied_label")
            continue
        if not check["source"]:
            flags.add("missing_assignment" if not check.get("rejected") else "scope_rejection")
        else:
            flags.add("unresolved_law")
        if set(check["differences"]) & {"actor", "condition", "quantities", "procedure"}:
            flags.add("fact_scope_review")
        if set(check["differences"]) & {"force", "exception"}:
            flags.add("legal_effect_review")
    return sorted(flags or {"unresolved_choice"})
