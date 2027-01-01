"""351. A common standalone arm without the development-only 274 channels."""

from law_rag.reasoning.integrated274_routes import plan
from law_rag.reasoning.integrated274_proof import validate
from .prepare_trial354 import requests, base, digest
from .run_span348 import SyntaxEngine


def decide(engine, q):
    routes = plan(q)
    primary = {
        name: [] for name in routes if name in {"category", "primary", "application"}
    }
    extra = {name: [] for name in routes if name not in primary}
    result, log = engine.decide(
        q,
        dict(paths=primary, stop=q.hold, detail={}),
        dict(paths=extra, detail=dict(routes=routes, blocked=[])),
    )
    for path in result["proofs"]:
        validate(q, path)
    if result["state"] in ("TRUE", "FALSE") and (
        q.hold
        or result["review"]
        or {p["truth"] for p in result["proofs"]} != {result["state"] == "TRUE"}
    ):
        raise ValueError("unlicensed conclusion")
    return result, log["stop"]


def replay(rows, day, idx):
    engine = SyntaxEngine(idx)
    groups = list(requests(rows, day))
    first = {
        key: decide(engine, q)
        for _, group in reversed(groups)
        for _, key, q in reversed(group)
    }
    records = []
    for layout, group in groups:
        checks = []
        for label, key, q in group:
            result, stop = decide(engine, q)
            if (result, stop) != first.pop(key):
                raise ValueError("order dependent verdict")
            checks.append(dict(result, claim=key, label=label, query=q.key, stop=stop))
        answer = base.project(layout, checks)
        if answer is not None and any(
            c["state"] not in ("TRUE", "FALSE") for c in checks
        ):
            raise ValueError("incomplete answer")
        records.append(dict(answer=answer, checks=checks))
    return records


def overlap(rows, day, batches):
    """Compare after prediction. No exam or claim content leaves the audit."""

    def fingerprints(items, date):
        return {
            digest("".join(q.text.split()))
            for _, group in requests(items, date)
            for _, _, q in group
        }

    seen = set()
    questions = set()
    for items, date in batches:
        seen.update(fingerprints(items, date))
        questions.update(map(digest, items))
    return dict(
        identical_questions=sum(digest(r) in questions for r in rows),
        identical_distinct_claims=len(fingerprints(rows, day) & seen),
    )
