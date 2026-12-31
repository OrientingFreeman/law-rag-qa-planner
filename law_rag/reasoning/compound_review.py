"""Only the original assertion enters reasoning. Never infer answers from siblings."""

from .compound_relations import review
from .compound_history import fingerprint, repetition, same_kind
from .compound_sources import Join
from .compound_tree import parse, leaves


def grouped(book, text):
    try:
        f = parse(text)
    except ValueError:
        return []
    if f.guard or f.result.op == "atom":
        return []
    joined = Join(text, book.day, "closed_group")
    for key in sorted(set(leaves(f.result))):
        paths = review(book, key)
        if not paths:
            return []
        for path in paths:
            joined.add(key, path["truth"], path["trace"])
    return joined.conclude(f.result)


def evaluate(book, text, archive, prior):
    if prior == "held":
        return [], []
    if prior == "veto":
        return [], fingerprint(book, text, archive)
    if prior == "blocked":
        return [], repetition(book, text)
    if prior != "no_schema":
        raise ValueError("unexpected previous state")
    joined = review(book, text) or grouped(book, text)
    return joined, joined or same_kind(book, text)
