"""Apply independently located evidence to each claim, before looking at model scores."""

from collections import defaultdict
from copy import deepcopy
import re
from .exam_doctrine_index import Doctrines
from .exam_opinion_links import OpinionLinks
from .exam_commentary import Commentary, existing_reviews
from .exam_lineage import Lineage
from .exam_cascade import checked, expand, grounded, statutory_links
from .exam_refutation import assess, trace
from .exam_readings import reading
from .exam_history import History
from .exam_generalization import remove_heading
from .exam_application import common
from .exam_decisions import layout_for, category, constrain
from .exam_independent import proof, update
from .exam_live import digest
from .exam_modality import standard
from .exam_scope import shape, comparison

DEFINITION = re.compile(
    r"형사소송법제(\d+)조제(\d+)호에서규정한‘([^’]+)’[은는](?:형사소송법제\1조[^.]{1,96}에준하여)?‘([^’]+)’[을를]의미한다$"
)


def definition(index, entry, claim):
    """A quoted definition has to be present in the actual item being interpreted."""
    if entry.tier != "checked":
        return
    u = index.units[entry.span.key]
    s = standard(index.verify(u.key, entry))
    m = DEFINITION.search(s)
    if not m or m[3] not in standard(u.title) or "의미" not in u.title:
        return
    law = index.units.get("cpa." + m[1] + ".0")
    if not law or not law.items:
        return
    if not re.search(
        r"(?<!\d)" + m[2] + r"\." + re.escape(m[3]) + r"(?=$|[.]\d|\d+\.)", standard(law.text)
    ):
        return
    t = standard(claim).replace("'", "’")
    c = re.fullmatch(r"[‘’]([^’]+)’[은는](.+?)[을를](의미한다|의미하지않는다)", t)
    if c and c.groups()[:2] == m.groups()[2:]:
        return dict(
            proof("quoted_statutory_definition", c[3] == "의미한다", [u, law]),
            location=entry.span.fingerprint,
        )


class Synthesis:
    def __init__(self, asof, docs, opinions, books=()):
        self.index = idx = Doctrines(asof)
        self.graph = Lineage(idx, docs)
        self.links = OpinionLinks(idx, opinions)
        self.extended = checked(asof)
        self.books = Commentary(idx)
        for data, issued, kind in books:
            self.books.ingest(data, issued, kind)
        self.exact = defaultdict(set)
        self.paths = []
        for k, u in idx.units.items():
            if u.items:
                continue
            if u.case:
                if (
                    u.status != "precedent_review"
                    or k in self.graph.hold
                    or u.ref in self.links.warnings
                ):
                    continue
                if not all(x.tier == "checked" for x in idx.entries[k] if x.span.section == "text"):
                    continue
            elif "준용" in u.text and (p := expand(idx.units, k)):
                self.paths.append(p)
            self.exact[reading(u.text).signature()].add(k)

    def describe(self):
        return dict(
            index=self.index.stats(),
            graph=self.graph.stats(),
            commentary=self.books.stats(),
            opinion_links=len(self.links.entries),
            opinions=self.links.pin,
            version_checks=sorted(set(self.extended) - set(self.index.units)),
        )

    def verify(self, p):
        if len(p["ids"]) != len(set(p["ids"])):
            raise ValueError("cycle")
        provenance = []
        for k, h in zip(p["ids"], p["hashes"], strict=True):
            if ".reason." in k:
                match = [
                    r
                    for r in self.links.entries
                    if r["source"] + ".reason." + str(r["start"]) == k
                    and digest(r) == p.get("verified")
                    and digest(r["text"]) == h
                ]
                if len(match) != 1 or p.get("original") != {
                    a: b for a, b in match[0].items() if a != "text"
                }:
                    raise ValueError("opinion drift")
                provenance.append(
                    dict(
                        id=k, source=match[0]["source"], day=match[0]["day"], full=match[0]["full"]
                    )
                )
                continue
            u = self.extended.get(k) or self.index.units.get(k)
            if (
                not u
                or u != self.index.asof.engine.sources.get(k)
                or digest(u.text) != h
                or u.day > self.index.day
            ):
                raise ValueError("stale edge")
            if u.case and (
                u.status != "precedent_review"
                or k in self.graph.hold
                or u.ref in self.links.warnings
                or u.ref in self.index.asof.engine.changed
            ):
                raise ValueError("unverified case")
            provenance.append(
                dict(id=k, source=u.source, day=u.day, extended=k not in self.index.units)
            )
        if not provenance:
            raise ValueError("missing witnesses")
        return dict(p, trace=provenance)

    def derive(self, claim, history, shared, keys):
        keys = set(keys)
        bound = history.bind(claim) if shared else None
        query = bound[0] if bound else claim
        signature = reading(query).signature()
        keys.update(self.exact.get(signature, ()))
        if not shared:
            for p in self.links.prove(query):
                yield self.verify(p)
            for p in statutory_links(self.extended, query):
                yield self.verify(p)
            for text, rows in self.paths:
                if (v := comparison(shape(text), shape(query))) is not None:
                    yield self.verify(
                        dict(proof("chained_incorporation", v, rows), projection=digest(text))
                    )
        for k in sorted(keys):
            u = self.index.units.get(k)
            if not u or u.items or k in self.graph.hold:
                continue
            if u.case:
                if u.status != "precedent_review" or u.ref in self.links.warnings or shared:
                    continue
                for e in self.index.entries[k]:
                    if p := definition(self.index, e, query):
                        yield self.verify(p)
                if not all(
                    e.tier == "checked" for e in self.index.entries[k] if e.span.section == "text"
                ):
                    continue
            if shared:
                if p := grounded(u, history, query):
                    if bound:
                        p["role"] = bound[1]
                    yield self.verify(p)
                if not bound:
                    continue
            a = assess(u.text, query)
            if a.value is None:
                continue
            p = dict(
                proof("located_" + a.basis, a.value, [u]), binding=a.binding, changes=a.differences
            )
            if bound:
                p["role"] = bound[1]
            yield self.verify(p)

    def analyse(self, row, prior):
        layout = layout_for(row)
        passage = common(row[0])
        history = History(passage)
        out = deepcopy(prior)
        out["chronology"] = history.trail()
        for label, t, c in zip(layout.labels, layout.claims, out["checks"], strict=True):
            if c["claim"] != digest([row[0], label, t]) or c["label"] != label:
                raise ValueError("claim drift")
            claim = remove_heading(t, layout)
            keys = [r["id"] for r in c["retrieval"]["hits"] if r["id"] in self.index.units]
            c["analysis"] = dict(
                existing=existing_reviews(self.index, row[0], claim),
                reading=reading(claim).signature(),
                commentary=self.books.lookup(row[0], claim, keys),
                comparisons=[
                    dict(key=k, **trace(self.index.units[k].text, claim)) for k in keys[:3]
                ],
            )
            c["state140"] = c["state"]
            if c["state"] == "CONFLICT" or category(row[0]):
                continue
            for p in self.derive(claim, history, bool(passage), keys):
                c["proofs"].append(dict(p, extension=True))
            update(c)
        return recompute(layout, out)


def recompute(layout, record, exclude=()):
    out = deepcopy(record) if exclude else record
    for c in out["checks"]:
        if c["state140"] == "CONFLICT":
            continue
        if exclude:
            c["proofs"] = [
                p
                for p in c["proofs"]
                if not (p.get("extension") and p["method"].startswith(exclude))
            ]
            c["state"] = c["state140"]
            update(c)
    limits = constrain(layout, out["checks"], out["relative"])
    return dict(out, limits=limits, choice=limits["rule_choice"])
