"""A role proposal can request a proof, never supply its truth value."""

import re
from .extract_schema import validate, parts
from .exam_live import digest
from .ratio_sections import sections, readings, bind, reasons, verify
from .ratio_review import challenge, resolve
from .ratio_scope import direct, endpoint

CONDITIONS = ("경우에는", "경우에", "경우")
SENSITIVE = re.compile(
    "다만|그러나|경우에만|경우에도|경우라도|경우로|때에만|한하여|제외|더라도|불구하고|아니면|아닌한|특별한사정|예외|원심|이사건|주장|사안|항상|한정|오직|반드시"
)


def grounding(src, tl):
    doc = tl.docs.get(src["source"])
    if not doc or doc["day"] > tl.day:
        raise ValueError("inactive source")
    raw = src["raw"]
    n = src["number"]
    if dict(sections(doc["summary"])).get(n) != raw:
        raise ValueError("paragraph mismatch")
    s = readings(raw)
    body = reasons(doc)
    item = body and bind(src["source"], doc, n, s, s, body)
    if not item or digest(verify(item, doc)) != digest(src["link"]):
        raise ValueError("source drift")
    return item


def split(text, kind, record):
    roles = validate(text, kind, record)
    if 0 in roles:
        return None, "unknown"
    if 4 in roles:
        return None, "fact"
    if 5 in roles:
        return None, "rationale"
    if 3 in roles or SENSITIVE.search(readings(text)):
        return None, "qualification"
    # A split through a Korean particle is not evidence of a new clause.
    if roles != [1, 2]:
        return None, "structure"
    left, right = [p.read(text) for p in parts(text)]
    if not left.endswith((" ", ",", "\t", "\n")):
        return None, "fragment"
    a, b = readings(left), readings(right)
    if not b or "." in readings(text) or a + b != readings(text):
        return None, "compound"
    for suffix in CONDITIONS:
        if a.endswith(suffix) and a[: -len(suffix)] and "경우" not in a[: -len(suffix)]:
            return (a[: -len(suffix)], suffix, b), "ok"
    return None, "connector"


def variants(scope):
    return [scope[0] + x + scope[2] for x in CONDITIONS]


def inspect(engine, src, text, context, claim, holding):
    item = grounding(src, engine.tl)
    q, c = split(text, "claim", claim)
    h, r = split(src["raw"], "holding", holding)
    if context:
        return [], "context"
    if not q:
        return [], "claim_" + c
    if not h:
        return [], "holding_" + r
    if q[0] != h[0]:
        return [], "condition"
    # The only bridge is an ordinary conditional particle. Preserve the
    # complete actor, object and modality, including embedded negatives.
    normalized = q[0] + h[1] + q[2]

    def frame(s):
        return direct(s) or endpoint(s)

    query = frame(normalized)
    source = frame(item.paragraph)
    if not query or not source or (query.issue, query.elements) != (source.issue, source.elements):
        return [], "effect"
    sign = query.positive == source.positive
    paths = []
    blocked = []
    for variant in variants(q):
        proofs, log = engine.inspect(variant, limit=0)
        if log["blocked"] or log["result"] == "counterevidence":
            blocked.append(log["result"])
        for p in proofs:
            if p["truth"] != sign:
                blocked.append("opposing rule")
            if (
                variant == normalized
                and p["trace"][0]["id"] == src["link"]["id"]
                and p["trace"][0]["hash"] == src["link"]["hash"]
            ):
                paths.append(
                    dict(
                        p,
                        method="grounded_conditional",
                        query=digest([text, context]),
                        bridge=digest(normalized),
                        extract=[digest(claim), digest(holding)],
                    )
                )
    # Include summaries without an admissible reasons link in the veto.
    for v in variants(h):
        for opposite in challenge(v):
            if any(
                opposite in readings(engine.tl.docs[k]["summary"])
                for k in engine.lookup.get(opposite[:4], ())
            ):
                blocked.append("opposite summary")
    return resolve(paths, blocked)
