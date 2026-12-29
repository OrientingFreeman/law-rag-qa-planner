"""Separate observable failure signals from causal attribution after grading."""


def signals(record, key):
    if record["choice"] == key:
        return []
    reasons = set()
    for check in record["checks"]:
        if not check["source"]:
            reasons.add("no_selected_source")
        if check["state"] in {"UNKNOWN", "CONDITIONAL", "CONFLICT"}:
            reasons.add(check["state"].lower())
        if check.get("counter"):
            reasons.add("opposing_candidate")
        for name in check.get("differences", []):
            reasons.add("review_" + name)
    if record["kind"] in {"matrix", "count", "group"}:
        reasons.add("combination")
    if record["base"] == key:
        reasons.add("routing_regression")
    if record.get("ruled_out_model"):
        reasons.add("model_disagrees_with_proof")
    return sorted(reasons or {"unresolved_choice"})


def relevance(labels):
    """Human review rubric: 2 decisive, 1 topical only, 0 unrelated, None unreviewed."""
    if any(x is not None and (type(x) != int or not 0 <= x <= 2) for x in labels):
        raise ValueError("invalid relevance label")
    n = sum(x is not None for x in labels)
    return dict(reviewed=n, decisive=labels.count(2), precision=labels.count(2) / n if n else None)
