"""Separate private, blinded annotations from predictions. No gold data during inference."""

from collections import Counter
from .exam_live import digest
from .exam_independent import truth


def obstacle(check, diagnostic):
    if truth(check) is not None:
        return "resolved"
    if check.get("blocked") or check.get("review"):
        return "authority_review"
    return next(
        (
            x
            for x in ("no_close_candidate", "review_only", "scope_gap")
            if x in diagnostic["signals"]
        ),
        "interpretation",
    )


def ticket(key, day, text, context, units):
    """Private sidecar. Omit question, position, predictions, ranks and truth labels."""
    if not text.strip() or any(not u.day or u.day > day for u in units):
        raise ValueError("undated or future input")
    evidence = {u.key: dict(ref=u.ref, day=u.day, body=u.text, source=u.source) for u in units}
    body = dict(asof=day, claim=text, context=context, sources=dict(sorted(evidence.items())))
    return dict(id=digest([key, body]), input=body, value=None, reason="", citations=[])


def annotations(original, completed):
    """Require unchanged private packets and a located rationale for each positive or negative vote."""

    def index(rows):
        by_id = {r["id"]: r for r in rows}
        if not rows or len(by_id) != len(rows):
            raise ValueError("empty/duplicate review")
        return by_id

    source = index(original)
    rows = index(completed)
    if source.keys() != rows.keys():
        raise ValueError("different sample")
    results = {}
    for key, r in rows.items():
        baseline = source[key]
        if set(r) != set(baseline) or r["input"] != baseline["input"]:
            raise ValueError("edited proposition or source")
        vote = r["value"]
        if vote is None:
            continue
        if type(vote) is not bool or not r["citations"] or not r["reason"].strip():
            raise ValueError("unexplained verdict")
        for ref in r["citations"]:
            u = baseline["input"]["sources"].get(ref["id"])
            a, b = ref["start"], ref["end"]
            if (
                not u
                or type(a) != int
                or type(b) != int
                or not 0 <= a < b <= len(u["body"])
                or u["body"][a:b] != ref["quote"]
            ):
                raise ValueError("unbound review quotation")
        results[key] = vote
    return results


def inventory(rows):
    origins = Counter()
    methods = Counter()
    states = Counter()
    missing = Counter()
    unique = set()
    for row in rows:
        missing[sum(truth(c) is None for c in row["checks"])] += 1
        for c, log in zip(row["checks"], row["audit"], strict=True):
            if log["id"] in unique or c["claim"] != log["claim"]:
                raise ValueError("unpaired audit")
            unique.add(log["id"])
            origins[log["before"]] += 1
            states[c["state"]] += 1
            if truth(c) is not None:
                if not c["proofs"] or c.get("review"):
                    raise ValueError("unsupported")
                methods.update(set(p["method"] for p in c["proofs"]))
    return dict(
        count=len(unique),
        origins=origins,
        states=states,
        methods=methods,
        missing={str(k): v for k, v in missing.items()},
        trace=digest([r["audit"] for r in rows]),
    )
