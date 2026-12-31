"""A role proposal can request a proof, never supply its truth value."""

import re
from itertools import product
from .extract_schema import validate, parts
from .exam_live import digest
from .ratio_sections import sections, readings, bind, reasons, verify
from .ratio_review import challenge, resolve
from .ratio_scope import direct, endpoint

CONDITIONS = ("경우에는", "경우에", "경우")
SENSITIVE = re.compile(
    "다만|그러나|경우에만|경우에도|경우라도|경우로|때에만|한하여|제외|불구하고|아니면|아닌한|특별한사정|예외|원심|이사건|주장|사안|항상|한정|오직|반드시"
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
    if not 2 <= len(roles) <= 4 or roles != [1] * (len(roles) - 1) + [2]:
        return None, "structure"
    chunks = [p.read(text) for p in parts(text)]
    for i in range(len(chunks) - 1):
        if chunks[i].endswith(("한 경우", "한 때")) and (
            m := re.match(r"에는?[,\s]+", chunks[i + 1])
        ):
            chunks[i] += m[0]
            chunks[i + 1] = chunks[i + 1][m.end() :]
    *guards, effect = chunks
    if any(not g.endswith((" ", ",", "\t", "\n")) for g in guards):
        return None, "fragment"
    tail = readings(effect)
    prefix = tuple(map(readings, guards))
    if not tail or "." in readings(text) or "".join(prefix) + tail != readings(text):
        return None, "compound"
    axes = []
    for g in prefix:
        suffix = next((s for s in CONDITIONS if g.endswith(s)), None)
        if suffix:
            if not g[: -len(suffix)] or "경우" in g[: -len(suffix)]:
                return None, "connector"
            axes.append(tuple(g[: -len(suffix)] + x for x in CONDITIONS))
        elif g.endswith(
            (
                "때에는",
                "하면",
                "되면",
                "있으면",
                "없으면",
                "하더라도",
                "하였다하더라도",
                "이라면",
                "한다면",
                "된다면",
            )
        ):
            axes.append((g,))
        else:
            return None, "connector"
    return (tuple(axes), "".join(prefix), tail), "ok"


def variants(scope):
    for guards in product(*scope[0]):
        yield "".join(guards) + scope[2]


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
    normalized = h[1] + q[2]

    def frame(s):
        return direct(s) or endpoint(s)

    query = frame(normalized)
    source = frame(item.paragraph)
    if not query or not source or (query.issue, query.elements) != (source.issue, source.elements):
        return [], "effect"
    sign = query.positive == source.positive
    if not sign and "더라도" in normalized:
        return [], "concession"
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
