"""313. Compare a title suggestion with complete sections, not individual cherry-picked articles."""

from .cite310_bind import Link, catalogue
from .align304_match import view, witness
from .align304_logic import proposition
from .propose316_extract import expected
from .passage_query import grams
from .exam_modality import standard


def lexical(task):
    """Transparent non-model comparator. Same masked input and three titles."""
    text = standard(task["text"])
    query = grams(text, 2)
    scores = []
    for title in task["titles"]:
        target = standard(title)
        hits = grams(target, 2) & query
        scores.append(2 * int(target in text) + len(hits))
    top = max(scores)
    article = (
        task["options"][scores.index(top)]
        if top >= 2 and scores.count(top) == 1
        else ""
    )
    return (*expected(proposition(task["text"])), article)


def options(doc, prop, article):
    v = view(doc)
    why, ev = witness(prop, v)
    if why != "matched" and v.layout.state != "missing":
        return "summary", None, None
    groups = {}
    for item, units in catalogue(doc["articles"]):
        if ev and item.number and item.number != ev["item"]:
            continue
        if any(u.law == "cpa" and u.article == article for u in units):
            groups.setdefault(units, []).append(item.stamp)
    if not groups:
        return "unlisted", None, None
    if len(groups) > 1:
        return "ambiguous", None, None
    units, stamps = next(iter(groups.items()))
    return "candidate", Link("linked", (), units, tuple(stamps), "proposal"), ev
