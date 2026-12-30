"""Source-bound proposition structure. Diagnostic fields alone cannot authorize a proof."""

from .exam_precedent_sources import rule, RECORD
from .exam_precedents import REVIEWED, forms
from .exam_live import digest


def locator(piece):
    return dict(start=piece["start"], end=piece["end"], hash=digest(piece["text"]))


def case_scope(u, changed):
    if not u.case:
        raise ValueError("case required")
    parsed = rule(dict(title=u.title, text=u.text))
    blocked = bool(u.ref in changed or parsed["separate_opinion"] or u.status != "precedent_review")
    facts = []
    holdings = []
    for clause in parsed["clauses"]:
        condition = clause["condition"]
        result = clause["conclusion"]
        start = (condition or result)["start"]
        end = result["end"]
        if RECORD.search(u.text[start:end]):
            facts.append(locator(dict(start=start, end=end, text=u.text[start:end])))
        holdings.append(
            dict(
                condition=locator(condition) if condition else None,
                effect=locator(result),
                qualifiers=[locator(x) for x in clause["qualifications"]],
            )
        )
    return dict(
        kind="case",
        id=u.key,
        source_hash=digest(u.text),
        issue_hash=digest(u.title),
        fact_mentions=facts,
        holdings=holdings,
        stance=parsed["stance"],
        review_only=blocked,
    )


def case_statements(u, changed):
    # A polarity marker in an unreviewed headnote is insufficient.
    if not u.case or REVIEWED.get(u.key) != u.ref:
        return ()
    info = case_scope(u, changed)
    if info["review_only"] or not info["stance"] or not info["holdings"]:
        return ()
    pair = forms(u.title)
    return tuple((t, (i == 0) == (info["stance"] == "적극")) for i, t in enumerate(pair))
