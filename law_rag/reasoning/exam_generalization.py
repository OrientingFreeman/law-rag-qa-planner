"""Stage 140. Evidence and rule scope are independent of logits, grading and paper IDs."""

from dataclasses import asdict
from copy import deepcopy
import re
from .exam_multisearch import MultiSearch
from .exam_adversarial import Adversarial
from .exam_scope_review import ScopeReview
from .exam_authority_graph import AuthorityGraph, order_reference, paired_holding, same_right
from .exam_elements import elements
from .exam_application import common
from .exam_decisions import category, layout_for, constrain
from .exam_independent import update
from .exam_live import digest
from .exam_modality import readings
from .exam_opposition import OppositionIndex
from .exam_analogies import Holdings
from .exam_asof import temporal_claims
from .exam_links import linked_claims


def remove_heading(text, layout):
    # Some matrix parsers retain the ordered column heading without a final
    # period. Only remove a complete sequence of matrix labels at the end.
    if layout.kind != "matrix" or not all(re.fullmatch("[ㄱ-ㅎ]", x) for x in layout.labels):
        return text
    return re.sub(r"\s+" + r"\s*".join(layout.labels) + r"\s*[.]?$", "", text)


class Generalization:
    def __init__(self, asof):
        self.asof = asof
        self.index = MultiSearch(asof.engine)
        self.adverse = Adversarial(self.index, asof.units)
        self.review = ScopeReview(asof)
        self.graph = AuthorityGraph(asof, self.review)
        self.legacy = OppositionIndex(asof.engine)
        self.holdings = Holdings(asof.engine)

    def retrieve(self, text):
        hits = self.adverse.search(text)
        seen = {h["id"] for h in hits}
        focused = self.index.rank(text, 6, set(self.review.items))
        for k in focused:
            if k not in seen:
                hits.append(dict(id=k, channels=["reviewed"]))
                seen.add(k)
        edges = self.graph.expand(seen)
        for edge in edges:
            hits.append(dict(id=edge.target, channels=["reference_path"]))
        return hits, edges

    def derive(self, text, topic="", shared=False, fixed=None):
        hits, edges = self.retrieve(text) if fixed is None else (fixed, [])
        ids = {r["id"] for r in hits}
        info = elements(text)
        trace = dict(frame=info.fingerprint(), hits=hits, edges=[asdict(e) for e in edges])
        if hits:
            nearest = self.asof.engine.sources[hits[0]["id"]]
            trace["top_differences"] = elements(nearest.text).differences(info)
        if shared:
            return [], trace
        proofs = []
        if not topic:
            proofs.extend(self.adverse.prove(text, hits))
            proofs.extend(self.graph.prove(text, ids))
            for combine in (order_reference, paired_holding, same_right):
                if p := combine(self.review, text, ids):
                    proofs.append(p)
        proofs.extend(self.review.search(hits, text, topic))
        if not topic:
            # Always collect competing proofs, including those from other readings.
            for alternate in readings(text):
                retry = self.legacy.search(alternate) + self.holdings.search(alternate)
                retry.extend(self.review.search(hits, alternate))
                retry.extend(linked_claims(self.asof.units, alternate))
                retry.extend(temporal_claims(self.asof.units, alternate))
                retry.extend(self.graph.prove(alternate, ids))
                if p := order_reference(self.review, alternate, ids):
                    retry.append(p)
                for p in retry:
                    if self.review.provenance(p) and not any(
                        old["ids"] == p["ids"] and old["truth"] == p["truth"] for old in proofs
                    ):
                        proofs.append(dict(p, reading=digest(alternate)))
        valid = []
        for p in proofs:
            provenance = self.review.provenance(p)
            if not provenance:
                raise ValueError("unverified evidence path")
            valid.append(dict(p, trace=provenance))
        return valid, trace

    def analyse(self, row, prior):
        layout = layout_for(row)
        topic = category(row[0])
        shared = bool(common(row[0]))
        out = deepcopy(prior)
        for label, text, c in zip(layout.labels, layout.claims, out["checks"], strict=True):
            if label != c["label"] or c["claim"] != digest([row[0], label, text]):
                raise ValueError("claim order")
            paths, trace = self.derive(remove_heading(text, layout), topic, shared)
            c["retrieval"] = trace
            if c["state"] == "CONFLICT":
                continue
            c["proofs"].extend(paths)
            update(c)
        limits = constrain(layout, out["checks"], out["relative"])
        return dict(out, limits=limits, choice=limits["rule_choice"])


def restrict(layout, record, registry=False, chains=False):
    """Ablate extensions without rerunning retrieval or inspecting model choices."""
    out = deepcopy(record)
    for c in out["checks"]:
        if c["state"] == "CONFLICT":
            continue
        c["proofs"] = [
            p
            for p in c["proofs"]
            if not (
                (
                    registry
                    and ("ranges" in p or p["method"] in {"corroborated_order", "related_holdings"})
                )
                or (
                    chains
                    and p["method"]
                    in {
                        "express_substitution",
                        "express_override",
                        "participation_limit",
                        "defined_warrant",
                        "claimant_list_transfer",
                        "corroborated_order",
                        "related_holdings",
                    }
                )
            )
        ]
        update(c)
    limits = constrain(layout, out["checks"], out["relative"])
    return dict(out, limits=limits, choice=limits["rule_choice"])
