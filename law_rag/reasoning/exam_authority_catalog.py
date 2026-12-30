"""Authority links are typed. Only complete, in-scope primary material can establish truth."""

from collections import Counter, defaultdict
from dataclasses import replace
from .exam_commentary import Commentary, requested
from .exam_reason_catalog import dated
from .exam_issue_retry import IssueSearch, LIMITS
from .exam_scoped_semantics import relation
from .exam_live import digest
from .exam_modality import standard
from .exam_elements import elements
from .exam_effect_graph import EffectGraph
from .exam_history import History
from .exam_scope_review import ScopeReview
from .exam_case_transfer import allegations
from .exam_independent import truth


def authority(u, doc):
    if not u.case:
        return "statute"
    if doc and (doc["ref"] != u.ref or doc["day"] != u.day):
        raise ValueError("wrong opinion")
    if doc and doc["change"]:
        return "change_review"
    if doc and doc["disputed"]:
        return "opinion_review"
    return "reviewed" if u.status == "precedent_review" else "discovery"


class AuthorityGraph:
    def __init__(self, search, catalog, books=()):
        idx = search.index
        self.index = idx
        self.scope = ScopeReview(idx.asof)
        self.day = idx.day
        self.books = Commentary(idx)
        for data, issued, kind in books:
            self.books.ingest(data, issued, kind)
        units = {k: idx.units[k] for k in sorted(search.allowed)}
        allowed = {u.source: (u.ref, u.day) for u in units.values() if u.case}
        self.docs, self.stats = dated(catalog, allowed, self.day)
        self.tiers = {}
        self.edges = set()
        self.spans = {}
        self.eligible = set()
        links = defaultdict(set)
        by_source = defaultdict(list)
        for k, u in units.items():
            by_source[u.source].append(k)
            tier = authority(u, self.docs.get(u.source))
            self.tiers[k] = tier
            if tier == "statute" or (
                tier == "reviewed"
                and all(
                    e.span.kind == "principle" for e in idx.entries[k] if e.span.section == "text"
                )
            ):
                self.eligible.add(k)
            for target in search.links.get(k, ()):
                if target in units:
                    links[k].add(target)
                    self.edges.add((k, "refers", target))
        for source, doc in self.docs.items():
            if doc["change"] or doc["disputed"]:
                continue
            for span in doc["spans"]:
                if span["kind"] != "principle":
                    continue
                k = f'{source}@{span["start"]}'
                origin = units[by_source[source][0]]
                units[k] = replace(origin, key=k, text=span["text"], title="", status="discovery")
                self.spans[k] = span
                self.tiers[k] = "reason_aligned" if span["corroborated"] else "reason_candidate"
                for root in by_source[source]:
                    self.edges.add((root, "reason", k))
                    links[root].add(k)
                    links[k].add(root)
                for ref, n in span["laws"]:
                    for key in idx.by_ref.get(ref, ()):
                        if (
                            key in units
                            and not units[key].case
                            and (not n or key.endswith("." + n))
                        ):
                            self.edges.add((k, "article", key))
                            links[k].add(key)
                            links[key].add(k)
        for k, u in units.items():
            f = elements(u.text)
            if f.mode:
                self.edges.add((k, "effect", f.operative))
            for field in ("positive", "negative", "exceptions"):
                self.edges.update((k, field, g) for g in getattr(f, field))
        for annotation in self.books.rows:
            for k in annotation["targets"]:
                if k in units:
                    self.edges.add((annotation["passage"], "commentary", k))
        self.units = units
        self.search = IssueSearch(units, self.day, links)

    def describe(self):
        return dict(
            day=self.day,
            snapshot=self.index.snapshot,
            opinions=self.stats,
            links=Counter(r for _, r, _ in self.edges),
            edges=digest(sorted(self.edges)),
            tiers=Counter(self.tiers.values()),
            secondary=self.books.stats(),
        )

    def evaluate(self, claim, stem, previous, history, context=False):
        prior = [h["id"] for h in previous["ranking"] if h["id"] in self.units]
        result = self.search.search(claim, stem, prior)
        premise = []
        for h in result["ranking"]:
            k = h["id"]
            u = self.units[k]
            if digest([u.ref, u.day, u.text]) != h["source"] or u.day > self.day:
                raise ValueError("changed search hit")
            eligible = k in self.eligible and not u.items
            h.update(
                length=len(u.text),
                tier=self.tiers[k],
                eligible=eligible,
                whole=k not in self.spans,
                opposed=False,
            )
            if eligible:
                premise.append(u)
                h["opposed"] = relation(u.text, claim) is False
        secondary = self.books.lookup(stem, claim, [u.key for u in premise])
        result["annotations"] = [r["passage"] for r in secondary]
        result["requested"] = requested(stem)
        result["secondary_conflict"] = any(r["status"] == "conflict_review" for r in secondary)
        paths = []
        if not context and not allegations(claim):
            graph = EffectGraph(premise, self.index.asof)
            paths = list(graph.prove(claim, history))
        result["paths"] = paths
        return result


def candidate(report):
    return next(
        (
            h
            for h in report["ranking"]
            if h["eligible"]
            and h["whole"]
            and h["quality"] >= 0.22
            and not h["mismatch"]
            and h["length"] <= LIMITS["chars"]
        ),
        None,
    )
