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


from .exam_auto import normal
from .exam_requirement_alignment import fields, usable
from .exam_claims import frame
import re

# Keep the complete source fingerprint even if a clause cannot be parsed.
GUARD = re.compile(r"(?:경우|때)(?:에는|에만|에도|라면)|(?:인|한|하는)경우(?=,|$)")
PROVISO = re.compile(r"(?<=\.)\s*(?:다만|단)(?:\s*[,，]|\s+)")
DEPENDENT = re.compile(
    r"제\d+(?:조|항|호)|전(?:\d+)?(?:조|항)|다음각|각호|준용|위의|이경우|동조|본항|[①-⑳]"
)


def statutory_scope(u, bank):
    if u.case:
        raise ValueError("statute required")
    parts = PROVISO.split(u.text)
    clauses = []
    for i, text in enumerate(parts):
        body = normal(text)
        f = frame("", text)
        cuts = list(GUARD.finditer(body))
        cut = cuts[-1].end() if cuts else 0
        clauses.append(
            dict(
                exception=bool(i) or f.exception,
                actors=f.actors,
                periods=f.numbers,
                timing=f.timing,
                condition=digest(body[:cut]) if cut else None,
                effect=digest(body[cut:]),
                force=fields(text)["force"],
                dependent=bool(DEPENDENT.search(body)),
            )
        )
    return dict(
        kind="statute",
        id=u.key,
        source_hash=digest(u.text),
        clauses=clauses,
        review_only=u.items or not usable(bank, u) or any(c["dependent"] for c in clauses),
    )


def describe(engine, key):
    if key is None:
        return None
    u = engine.sources[key]
    if u.day > engine.day:
        raise ValueError("future authority")
    return case_scope(u, engine.changed) if u.case else statutory_scope(u, engine.bank)
