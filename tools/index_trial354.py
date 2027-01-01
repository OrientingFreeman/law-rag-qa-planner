"""350. Rebuild dated legal indexes without year-specific prediction packets."""

from . import run_span348 as span
from . import run_bridge328 as bridge
from .prepare_trial354 import DAY
from .run_span348 import core, digest, load, snapshots, archive


def dated(book, laws, supplement):
    if (
        not book.history
        or any(v["day"] > book.day for v in book.history)
        or any(v.day > book.day for group in laws.values() for v in group)
        or any(
            v["day"] > book.day
            for pool in (book.tl.docs, supplement.docs)
            for v in pool.values()
        )
    ):
        raise ValueError("future authority")
    if book.day == DAY and (book.current["id"], book.current["day"]) != (
        "l153907",
        "2014-05-14",
    ):
        raise ValueError("wrong transfer edition")
    return dict(
        day=book.day,
        statute=book.current["id"],
        effective=book.current["day"],
        cases=len(book.tl.docs),
        additional=len(supplement.docs),
        editions=sum(map(len, laws.values())),
        archive=supplement.manifest,
    )


def build(folder, pool, sources, day, matcher, backwards=False):
    docs, laws, history, _, warnings, _ = core.src.materials(
        folder, pool, sources / "court", sources / "extra", sources / "ground"
    )
    versions, records = snapshots.load(sources / "run328")
    if digest(records) != core.read(span.LOCK)["editions"]:
        raise ValueError("changed editions")
    book = core.Book(core.Timeline(docs, day, [], warnings), history)
    index = span.Index(book, reverse=backwards)
    library = span.library(span.editions(history, laws, load(sources / "run226")), day)
    linked = span.Linked(index, span.Aligned(index, reverse=backwards), library)
    expanded = bridge.expand(library, versions, day)
    restored, _ = bridge.restore(index, linked, expanded)
    idx = matcher(
        linked,
        restored,
        expanded,
        index.graph,
        reverse=backwards,
        applications=archive.load(sources / "supp"),
    )
    return idx, dict(
        dated(book, expanded, idx.supplement),
        index=idx.manifest,
        linked=linked.manifest,
    )
