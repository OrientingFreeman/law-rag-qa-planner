"""355. Use the same dated criminal procedure text across the integrated readers."""

from datetime import date
from .exam_editions import Engine, extend_cases, supplements
from .exam_live import digest

CPA = "001671"


def calendar(history, laws, day):
    """Keep the full history for continuity, and a unique modern edition per effective date."""
    cutoff = date.fromisoformat(day)
    by_date = {}
    other = {}
    for v in [*history, *laws.values()]:
        effective = date.fromisoformat(v["day"])
        if effective > cutoff:
            continue
        if v.get("law", CPA) != CPA:
            other[v["id"]] = v
            continue
        # The primary bank starts in 2012. Earlier same-day amending acts
        # are separate inputs to the continuity and enactment readers.
        if v["day"] < "2012-08-05":
            continue
        candidate = dict(v, law=CPA)
        if by_date.setdefault(v["day"], candidate) != candidate:
            raise ValueError("inconsistent effective edition")
    if not by_date:
        raise ValueError("no eligible edition")
    ordered = [by_date[k] for k in sorted(by_date)]
    # One law ID can have several commencement dates. Never key the timeline by ID alone.
    versions = {**other, **{v["id"] + "@" + v["day"]: v for v in ordered}}
    return ordered, versions


def dated_engine(day, history, versions, bank, metadata, additional):
    cases = {k: d for k, d in bank.items() if "docket" in d}
    cases.update(metadata)
    docs = {**cases, **{v["id"] + "@" + v["day"]: v for v in history}}
    engine = Engine(docs, day)
    if engine.bank.edition != history[-1]:
        raise ValueError("stale synthesis edition")
    extend_cases(engine, additional)
    prior = {u.text for u in engine.sources.values() if u.key.startswith("rule.")}
    for u in supplements(versions, day):
        if u.text not in prior:
            engine.sources[u.key] = u
    return engine


def stamp(book, edition):
    current = book.current
    if book.day < edition["day"] or any(
        edition[k] != current[k] for k in ("id", "day", "rows")
    ):
        raise ValueError("inconsistent reader cutoffs")
    return dict(
        day=book.day,
        edition=current["id"],
        effective=current["day"],
        rows=digest(current["rows"]),
    )
