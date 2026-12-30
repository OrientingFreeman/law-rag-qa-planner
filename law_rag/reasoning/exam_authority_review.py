"""Review historical proofs against current as-of evidence and keep secondary opinions separate."""

from .exam_independent import truth, update

from .exam_doctrine import article_refs, DOCKET
from .exam_effect_graph import EffectGraph
from .exam_case_transfer import allegations
from .exam_hybrid import BM25
from .exam_live import digest
from .exam_panel import signal

SECONDARY = {"author", "통설", "소수설", "다수설", "반대설"}


def screen(proof, graph):
    if not proof["ids"] and proof["method"] == "explicit_clock" and not proof["trace"]:
        return None if graph.index.asof.provenance(proof) == [] else "facts"
    if (
        proof["ids"] != [t["id"] for t in proof["trace"]]
        or not proof["ids"]
        or len(proof["ids"]) != len(proof["hashes"])
    ):
        raise ValueError("incomplete original trace")
    # A pinned span and its dated statutory anchors are a narrower credential
    # than promoting the whole case from discovery to precedent.
    certified = any(t.get("span") for t in proof["trace"])
    if certified:
        if graph.scope.provenance(proof) != proof["trace"]:
            return "unverified_span"
        if "ranges" in proof:
            span = graph.scope.items.get(proof["ids"][0])
            if not span or tuple(map(tuple, proof["ranges"])) != span.ranges:
                return "different_span"
        elif proof["method"] not in {"related_holdings", "corroborated_order"}:
            return "unknown_binding"
    for t, h in zip(proof["trace"], proof["hashes"], strict=True):
        k = t["id"]
        if not t["day"] or t["day"] > graph.day:
            return "date"
        if ".reason." in k:
            # Already pinned, hand-checked majority excerpts from the 148 control.
            if not t.get("full") or not proof["method"].startswith("opinion_"):
                return "unknown_excerpt"
            doc = graph.docs.get(t["source"])
            if doc and (doc["full"] != t["full"] or doc["day"] != t["day"]):
                raise ValueError("changed opinion")
            if doc and doc["change"]:
                return "change_review"
            continue
        u = graph.index.asof.engine.sources.get(k)
        if not u or (u.source, u.day, digest(u.text)) != (t["source"], t["day"], h):
            raise ValueError("different source")
        if not u.case and t.get("extended"):
            continue
        if k not in graph.units:
            return "withheld"
        if graph.tiers[k] == "discovery" and certified and t.get("span"):
            continue
        if graph.tiers[k] not in ("statute", "reviewed"):
            return graph.tiers[k]
    return None


def decide(c, report, paths, graph):
    kept = []
    blocked = []
    seen = set()
    for p in c["proofs"] + paths:
        key = digest(p)
        if key in seen:
            continue
        seen.add(key)
        reason = screen(p, graph)
        if reason:
            blocked.append(reason)
        else:
            kept.append(p)
    result = update(dict(c, proofs=kept))
    required = set(report["requested"])
    if required & SECONDARY or "constitutional" in required:
        blocked.append("different_requested_authority")
        kept = []
        result = update(dict(result, proofs=[]))
    if c["state"] == "CONFLICT":
        result["state"] = "CONFLICT"
    result["review"] = result["state"] == "CONFLICT" or (bool(blocked) and not kept)
    result["blocked"] = blocked
    return result


def proposal(c, item):
    # A separate diagnostic only. A model label cannot become a verified proposition.
    vote = item["vote"]
    if not vote or truth(c) is not None or c.get("review"):
        return None
    h = next(h for h in item["report"]["ranking"] if h["id"] == vote["id"])
    if not h["eligible"] or not h["whole"] or h["mismatch"]:
        return None
    strength, method = signal(
        [
            dict(
                vote,
                hit=dict(
                    h,
                    excerpt=vote["source"],
                    kind="law" if h["tier"] == "statute" else "case",
                    complete=True,
                ),
            )
        ]
    )
    return strength > 0 if method == "used" else None


class Backstop:
    def __init__(self, graph):
        self.graph = graph
        self.index = BM25(
            {k: u.text for k, u in graph.units.items() if k in graph.eligible and not u.items}
        )

    def run(self, claim, item, history, context):
        report = item["report"]
        ids = {h["id"] for h in report["ranking"]}
        scores = self.index.rank(claim)
        top = sorted(scores, key=lambda k: (-scores[k], k))[:8]
        additions = [k for k in top if k not in ids]
        paths = []
        if additions and not context and not allegations(claim):
            pool = additions + [h["id"] for h in report["ranking"] if h["eligible"]]
            graph = EffectGraph([self.graph.units[k] for k in pool], self.graph.index.asof)
            paths = [p for p in graph.prove(claim, history) if set(p["ids"]) & set(additions)]
        refs = [(ref, part) for ref, part in article_refs(claim)]
        missing = sum(
            not any(
                k.startswith("cpa.") and (not part or k.endswith("." + part))
                for k in self.graph.index.by_ref.get(ref, ())
            )
            for ref, part in refs
        )
        missing += sum(m[0] not in self.graph.index.by_ref for m in DOCKET.finditer(claim))
        return dict(ids=additions, paths=paths, missing=missing)
