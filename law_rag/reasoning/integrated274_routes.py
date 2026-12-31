"""271. Select by legal form and search both directions before deciding."""

from .exam_grounded_search import LegalIndex
from .exam_guard_proof import Resolver
from .exam_live import digest
from .meaning_review import Reviewer
from .meaning_frame import parse
from .compound_history import fingerprint, repetition
from .ratio_sections import readings
from .passage_links import BRIDGES


def plan(q):
    if q.hold:
        return ()
    if q.goal or q.context:
        return ("application",)
    if q.topic:
        return ("category",)
    # Always consult the opposite reading and the effective editions. Narrow,
    # issue-specific routes can resolve a distinction or a legislative transition.
    routes = ["primary", "application", "guard", "passage", "statute", "opinion"]
    s = readings(q.text)
    if "지문채취" in s:
        routes.append("enactment")
    if any(b.name == "repeated_confession" and b.assertion(s) for b in BRIDGES):
        routes.append("distinction")
    return tuple(routes)


class Routes:
    def __init__(self, book, catalog, certificates, laws, history, editions, archive):
        self.book = book
        self.archive = archive
        self.day = book.day
        if catalog.day != self.day:
            raise ValueError("mixed authority dates")
        self.index = LegalIndex(catalog.units, self.day, certificates["links"])
        self.resolver = Resolver(catalog, certificates)
        self.reader = Reviewer(book.tl, laws, history, editions)

    def search(self, q):
        if q.day != self.day or not q.text.strip():
            raise ValueError("invalid query")
        routes = plan(q)
        paths = {}
        report = dict(routes=routes, blocked=[])
        if "guard" not in routes:
            return paths, report
        # No raw question stem goes to the index. It can contain other choices.
        hits = self.index.find("", q.text)
        pairs, rules = self.resolver.derive(q.text, hits["ids"])
        paths.update(passage=pairs, guard=rules)
        report.update(
            search=digest(hits),
            missing=hits["missing"],
            channels={k: len(v) for k, v in hits["channels"].items()},
        )
        matches, audit = self.reader.review(q.text, "")
        report.update(blocked=audit.get("blocked", []), frame=audit["frame"])
        paths["statute"] = []
        paths["opinion"] = []
        for p, stage in matches:
            if (
                stage not in (222, 225)
                or p["frame"] != parse(q.text).verify(q.text)
                or p["query"] != digest([q.text, ""])
            ):
                raise ValueError("detached legal interpretation")
            lane = "opinion" if any(t.get("document") for t in p["trace"]) else "statute"
            paths[lane].append(p)
        if "enactment" in routes:
            paths["enactment"] = fingerprint(self.book, q.text, self.archive)
        if "distinction" in routes:
            paths["distinction"] = repetition(self.book, q.text)
        return paths, report
