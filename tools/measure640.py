"""Private development comparison. The reader never receives annotation identifiers."""

from pathlib import Path
from law_rag.reasoning import grounded640 as engine
from .structured_exam_probe import annotations, bind, digest
from .direct_exam_probe import sample, selection
from .measure570 import pages


def manual(text, record):
    bind(text, record)

    def parts(key):
        return tuple(
            engine.Part(a, b, name[0] == "+", name[1:]) for name, a, b in record[key]
        )

    return engine.Reading(digest(text), parts("guards"), parts("effects")).verify(text)


def inputs(root, side):
    records = annotations(root, side)
    ref, plan = selection()
    if side == "claims":
        data = {
            digest(q.text): q.text
            for year, _, groups in pages(root, False)
            if year in (2019, 2020)
            for _, group in groups
            for _, _, q in group
            if digest(q.text) in records
        }
    else:
        import json

        data = {
            d["key"]: d["body"][slice(*plan[d["key"]][:2])]
            for d in json.loads((root / "court570.json").read_bytes())
            if d["key"] in records
        }
    expected = {
        k if side == "claims" else v for k, v in ref.items() if plan[v][2] == "direct"
    }
    if data.keys() != records.keys() or expected != data.keys():
        raise ValueError("incomplete population")
    return [(t, manual(t, records[k])) for k, t in data.items()]


def coverage(items, extract):
    """Recall diagnostic only. Overlap does not imply semantic equivalence."""
    from collections import Counter

    counts = Counter()
    for text, ref in items:
        rows = list(extract(text))
        counts["texts"] += 1
        counts["with_candidate"] += int(bool(rows))
        counts["candidates"] += len(rows)
        for key in ("guards", "effects"):
            for part in getattr(ref, key):
                counts[key] += 1
                if any(
                    x.start <= part.start and part.end <= x.end
                    for row in rows
                    for x in getattr(row, key)
                ):
                    counts[key + "_contained"] += 1
    return dict(counts)
