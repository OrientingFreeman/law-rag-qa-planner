"""263. Single-query deterministic replay. No exam vectors, option positions or model votes."""

from .exam_application import Application, bound_facts, stamps
from .exam_generalization import Generalization
from .exam_history import History
from .passage_review import Review
from .passage_query import query
from .passage_links import BRIDGES
from .ratio_sections import readings
import re
from .exam_live import digest
from .exam_guard_proof import merge
from .exam_independent import truth
from .rebuttal import examine, resolve
from .rebuttal_search import CounterSearch, dated
from .rule_graph import Authorities
from .rule_registry import Registry
from .joint_relations import Relations
from .joint_atoms import split
from .doctrine_expansion import Expansion
from .inference_engine import Reasoner
from .logic_engine import Engine
from .logic_references import Book as Statutes
from .logic_scope import scoped
from .ratio_review import Index
from .compound_review import evaluate
from .semantics256_review import Reviewer
from .ground262_apply import Apply
from .ground262_graph import Graph


def observation(check, query, routes, candidates, reason):
    return dict(
        query=query,
        routes=routes,
        candidates=candidates,
        methods=sorted({p["method"] for p in check["proofs"]}),
        conclusion=truth(check),
        stop=reason,
        evidence=digest(check["proofs"]),
    )


class Fresh:
    def __init__(
        self, book, laws, cases, warnings, inventory, notes, archive, decisions, synthesis
    ):
        self.synthesis = synthesis
        self.asof = synthesis.index.asof
        self.app = Application(self.asof)
        self.general = Generalization(self.asof)
        self.passage = Review(book.tl, book.history)
        self.book = book
        self.archive = archive
        day = book.day
        graph = Authorities(day, laws, cases, warnings, inventory)
        self.search = CounterSearch(graph.units.values(), day)
        self.registry = Registry(graph)
        self.relations = Relations(graph)
        self.expansion = Expansion(book.tl, Authorities(day, laws, {}, {}, {}))
        self.reasoner = Reasoner(graph, book.tl, book.history)
        edition = max(
            (v for v in laws.values() if v["law"] == "001671" and v["day"] <= day),
            key=lambda v: v["day"],
        )
        statutes = Statutes(edition, day)
        self.logic = Engine(statutes, book.tl, book.history, notes, dated({}, {}, laws, day))
        self.ratio = Index(book.tl, book.history, statutes)
        self.semantic = Reviewer(book)
        self.graph = Apply(Graph(book, decisions))

    def historical(self, text, context):
        shared = bool(context)
        paths, report = self.general.derive(text, shared=shared)
        hits = [h["id"] for h in report["hits"]]
        paths.extend(self.synthesis.derive(text, History(context), shared, hits))
        older = self.app.derive(context, bound_facts(context), stamps(context), text, True)
        if not shared:
            older.extend(self.app.base.scope.search(text))
            older.extend(self.app.base.chains.index.search(text))
        for p in older:
            trace = self.asof.provenance(p)
            if trace is not None:
                paths.append(dict(p, trace=trace))
        return paths

    def passages(self, text):
        q = query(text)
        keys = set()
        for bridge in BRIDGES:
            if bridge.assertion(readings(text)):
                keys.update(k for k, t in self.book.titles.items() if re.search(bridge.title, t))
        return self.passage.review(q, sorted(keys))[0] if keys else []

    def decide(self, text, context="", *, blocked=False):
        q = digest([text, context, self.book.day])
        report = examine(self.search, text, bool(blocked or context), claim_id=q)
        keys = [h["id"] for h in report["candidates"]]
        check = resolve("_", q, report)
        routes = {}

        def done(reason):
            return check, observation(check, q, routes, len(keys), reason)

        if blocked:
            return done("scope")
        earlier = self.historical(text, context)
        routes["retrieved"] = len(earlier)
        check = merge(check, earlier)
        if context:
            return done("context" if truth(check) is None else "proved")
        check = self.registry.extend(text, check, report)
        if report["blocked"] or report["proposal"] or check.get("review"):
            return done("review")
        paths, _ = self.relations.prove(text, keys)
        if split(text) and not paths:
            check = dict(check, state="UNKNOWN", review=True)
            return done("compound")
        check = merge(check, paths)

        def paths204():
            groups, _ = self.reasoner.evaluate(text, "", keys)
            return [p for v in groups.values() for p in v]

        def paths210():
            groups = self.logic.proofs(text, scoped(text))
            return [p for v in groups.values() for p in v]

        def paths244():
            return evaluate(self.book, text, self.archive, "no_schema")[1]

        for name, search in (
            ("expansion", lambda: self.expansion.propose(text, keys)[0][-1]),
            ("inference", paths204),
            ("logic", paths210),
            ("ratio", lambda: self.ratio.inspect(text)[0]),
            ("passages", lambda: self.passages(text)),
            ("compound", paths244),
            ("alignment", lambda: self.semantic.review(text)[0]),
            ("ground", lambda: self.graph.review(text)),
        ):
            if truth(check) is not None or check.get("review"):
                break
            paths = search()
            routes[name] = len(paths)
            check = merge(check, paths)
        if check.get("review"):
            return done("review")
        if truth(check) is not None:
            return done("proved")
        return done("unmatched" if keys else "retrieval")
