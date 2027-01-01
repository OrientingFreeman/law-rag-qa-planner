"""404. Search dated sources before interpretation. No lexical hit is a proof."""

import re
from .match366_frame import surface

# Splitting for recall is deliberately independent of splitting for inference.
BREAK = re.compile(
    r"(?<=없으나),?|(?<=있으나),?|(?<=없고),?|(?<=있고),?|(?<=하지만),?|(?<=하면서도),?|(?<=하여야하고),?|(?<=된다)\.그리고"
)


def search(index, q):
    if q.day != index.book.day or not q.text.strip():
        raise ValueError("invalid proposition")
    if q.topic or q.context or q.goal or q.hold:
        return ()
    raw = surface(q.text)
    parts = BREAK.split(raw)
    queries = [raw]
    if 1 < len(parts) <= 6:
        queries.extend(p for p in parts if len(p) >= 10)
    found = {}
    for fragment in queries:
        for hit in index.sections.rank(fragment, frozenset()):
            # Preserve different numbered issues even within one opinion.
            found.setdefault((hit.key, hit.number), hit)
    return tuple(found[k] for k in sorted(found))
