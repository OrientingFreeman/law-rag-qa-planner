"""361. Replay the actual counter-search, including review-only and contrary hits."""

import argparse
from pathlib import Path
from .freeze_port360 import (
    DAYS,
    core,
    projection_groups,
    paper,
    digest,
    persist,
    private,
    LOCK,
)
from .prepare_port360 import calendar
from law_rag.reasoning.exam_editions import load_cache, LAW_PIN
from law_rag.reasoning.rebuttal_search import CounterSearch, dated
from law_rag.reasoning.link334_search import grams
from law_rag.reasoning.rebuttal_alignment import differences


def inspect_hits(search, q, report):
    if report["query"] != digest([q.text, q.context, q.day]):
        raise ValueError("unbound retrieval log")
    channels = search.search(q.text)
    keys = list(dict.fromkeys(k for v in channels.values() for k in v))
    if len(keys) != report["candidates"]:
        raise ValueError("changed candidate count")
    terms = grams(q.text)
    hits = []
    for key in keys:
        u = search.units[key]
        other = grams(u.text)
        overlap = len(terms & other)
        hits.append(
            dict(
                id=key,
                source=u.source,
                trace=digest(u.trace()),
                eligible=u.eligible,
                kind=u.kind,
                channels=sorted(c for c, v in channels.items() if key in v),
                dice=20000 * overlap // max(1, len(terms) + len(other)),
                differences=differences(u.text, q.text),
            )
        )
    return dict(query=q.key, stop=report["stop"], hits=hits)


def audit(folder, pool, root, year):
    day = DAYS[year]
    out = root / "match366"
    private(out)
    log = core.checked(
        root / "port/normal" / f"port{year}", core.read(LOCK)["predictions"][str(year)]
    )
    packet = core.checked(root / "port" / f"channels{year}", log["channels"])
    rows = paper(pool, root, year)
    if packet["day"] != day or digest(rows) != log["paper"]:
        raise ValueError("changed inputs")
    data = core.src.load_pool(pool)
    _, versions = calendar(
        core.checked(folder / "historical", core.src.HISTORY),
        load_cache(folder / "laws", LAW_PIN),
        day,
    )
    search = CounterSearch(dated(data["cases"], data["warnings"], versions, day), day)
    records = []
    for _, group in projection_groups(rows, day):
        for _, key, q in group:
            initial = packet["answers"][q.key]["primary"]["detail"].get("initial")
            if initial is not None and initial["stop"] == "unmatched":
                records.append(dict(inspect_hits(search, q, initial), claim=key))
    persist(
        out / f"audit{year}", dict(year=year, packet=log["channels"], records=records)
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool", "root"):
        p.add_argument(name, type=Path)
    p.add_argument("year", type=int, choices=DAYS)
    audit(**vars(p.parse_args()))
