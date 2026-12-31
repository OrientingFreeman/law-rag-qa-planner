"""267. Resolve only the question's task and common facts, never other assertions."""

from dataclasses import replace
import re

from .exam_all_claims import complete
from .exam_independent import truth
from .exam_live import digest
from .exam_guard_proof import merge
from .logic_tree import clean, split_outer
from .meaning_norm import proof
from .ratio_sections import readings
from .trial268_facts import Scene
from .trial268_chain import authorities, opinions, statutory
from .trial268_match import Matcher

GOAL = re.compile(
    r"(?:[甲乙丙丁A-Z]에대한)?공소사실에관하여공소장변경이(허용되는|허용되지않는)것은"
)
JOIN = re.compile(r"(?<=다)[.。](그리고|또는|그러나)|(?<=있|없|하|되)(고,|지만,?)")
# A review flag can be discharged only by an independent, scoped primary source.
CLEARANCE = {("opinion_review",): "review_joinder", ("change_review",): "review_retrial"}


def assignment(stem, layout):
    if layout.kind != "context" or layout.patterns or len(layout.labels) != 4:
        return layout, ""
    m = GOAL.fullmatch(clean(stem.partition("?")[0]))
    if not m:
        return layout, ""
    positive = m[1] == "허용되는"
    patterns = tuple(tuple((i == j) == positive for j in range(4)) for i in range(4))
    return replace(layout, kind="single", patterns=patterns), "공소장변경이 허용된다"


def render(layout, checks, relative=False):
    if any(truth(c) is None or c.get("review") for c in checks):
        return None
    return complete(layout, checks, relative)


def bind_check(old, paths):
    if not paths:
        return old
    if old.get("review"):
        method = CLEARANCE.get(tuple(old.get("blocked", [])))
        if (
            not method
            or old["state"] != "UNKNOWN"
            or old["proofs"]
            or len(paths) != 1
            or paths[0]["method"] != method
        ):
            return old
        old = dict(
            old, review=False, cleared=digest(old), blocked=[], previous_blocks=old["blocked"]
        )
    return merge(old, paths)


def children(s):
    joins = split_outer(s, JOIN)
    if len(joins) != 1:
        return
    j = joins[0]
    a, b = s[: j.start()], s[j.end() :]
    if not a or not b:
        return
    if j[2]:
        a += "다"
    return ("or" if j[1] == "또는" else "and"), a, b


class Review:
    def __init__(self, book, graph):
        if graph.day != book.day:
            raise ValueError("different cutoffs")
        self.graph = graph
        self.matcher = Matcher(graph)
        self.sources = dict(authorities(book))
        self.quotation = readings(book.current["rows"].get("cpa.364-2.0", {}).get("text", ""))

    def leaf(self, scene):
        candidates = self.matcher.compare(scene)
        paths = list(statutory(scene, self.graph, candidates))
        paths.extend(opinions(scene, self.sources, self.graph.day, self.quotation))
        return paths, candidates

    def review(self, text, context="", goal=""):
        raw = text
        if goal:
            if goal != "공소장변경이 허용된다" or not clean(text).endswith("경우"):
                return [], dict(stop="task")
            text = clean(text) + "에는" + goal
        try:
            scene = Scene(text, context)
        except ValueError:
            return [], dict(stop="parse")
        audit = dict(scene=scene.audit(), raw=digest([raw, context, goal]))
        if scene.comparison:
            # A difference in dates, amounts or labels does not decide legal identity.
            return [], dict(audit, stop="identity")
        if scene.resolved() is None:
            return [], dict(audit, stop="binding")
        paths, candidates = self.leaf(scene)
        if not paths and not goal and (parts := children(clean(raw))):
            op, a, b = parts
            groups = [self.leaf(Scene(child, context))[0] for child in (a, b)]
            audit["children"] = [len(group) for group in groups]
            if all(len({p["truth"] for p in g}) == 1 for g in groups):
                selected = [g[0] for g in groups]
                value = (any if op == "or" else all)(p["truth"] for p in selected)
                units = {digest(t): t for p in selected for t in p["trace"]}
                paths = [
                    dict(
                        proof(
                            raw,
                            "complete_clauses",
                            value,
                            list(units.values()),
                            operator=op,
                            children=selected,
                        ),
                        query=scene.query,
                    )
                ]
            else:
                return [], dict(audit, stop="compound")
        if any(
            p["query"] != scene.query
            or not p["trace"]
            or any(s["day"] > self.graph.day or not s["hash"] for s in p["trace"])
            for p in paths
        ):
            raise ValueError("detached path")
        audit["candidates"] = candidates
        if len({p["truth"] for p in paths}) > 1:
            return [], dict(audit, stop="conflict")
        stop = "proved" if paths else ("conditions" if candidates else "no_rule")
        return paths, dict(audit, stop=stop)
