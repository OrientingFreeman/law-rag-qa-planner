"""387. Attribute each retrieved passage's first failed source check, post hoc."""

from .dep384_sources import licensed
from .match366_frame import digest
from .route372_rank import provisions
from .align304_sections import restore, references_for
from .auto298_graph import references, legislation


def screen(index, hit, laws):
    key = hit.key
    if hit.lane == "law":
        if hit.stamp != digest(laws[key]["text"]):
            raise ValueError("changed paragraph")
        return "comparable" if licensed(index, key) else "statute_scope_or_form"
    book = index.book
    doc = book.tl.docs.get(key)
    if not doc:
        return "supplement"
    if doc["day"] > book.day or not any(
        item.number == hit.number and digest(item.raw) == hit.stamp
        for item in restore(doc[hit.lane]).items
    ):
        raise ValueError("changed court item")
    status, parts, rules = index.semantic.court.inspect(key)
    if status == "review":
        return "review"
    item = next(
        (x for x in restore(doc["summary"]).items if x.number == hit.number), None
    )
    if not item:
        return "no_matching_summary"
    if any(u[0]["summary"] == item.stamp for _, u in rules):
        return "comparable"
    if not any(p.lane == "principle" for p in parts):
        return "no_independent_principle"
    refs = references(references_for(doc["articles"], item.number).rstrip(" /"), 0)
    if not refs:
        return "citation_scope"
    if not any(v["day"] <= doc["day"] for v in book.history):
        return "predates_history"
    if not legislation(book, refs, doc["day"]):
        return "continuity"
    return "corroboration_or_form"


def inspect(index, hits):
    laws = dict(provisions(index))
    return [screen(index, h, laws) for h in hits]
