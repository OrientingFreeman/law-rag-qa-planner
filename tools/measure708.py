"""Replay the 658 review shortlist. Keep text and annotation caches outside Git."""

from collections import Counter, defaultdict
import json
from pathlib import Path
from tools.measure658 import (
    available,
    inputs,
    Reader,
    private,
    digest,
    DATA,
    eng,
    eligible_spans,
)
from law_rag.reasoning import grounded640 as g
from functools import lru_cache


def build(root):
    from law_rag.reasoning.auto588 import changes

    reader, packets = inputs(root, Reader)
    docs = reader.docs
    h = changes(list(docs.values()))

    @lru_cache(maxsize=4096)
    def spans(k):
        return eligible_spans(docs[k]["body"], reader.rules[k])

    rows = []
    for year, _, groups in packets:
        for _, group in groups:
            for _, _, q in group:
                item = dict(year=year, claim=q.text, day=q.day, options=[])
                rows.append(item)
                if q.hold or q.topic or q.context or q.goal:
                    continue
                keys = available(dict(hits=reader.rank(q), day=q.day), docs, h)
                active = {
                    (k, s.start, s.end)
                    for k in keys
                    for rule, s in spans(k)
                    if reader.active(rule, q.day)
                }
                for c in eng.shortlist(q.text, docs, keys):
                    s = c.span
                    d = docs[c.key]
                    check = eng.inspect(q.text, c, d["body"])
                    item["options"].append(
                        dict(
                            key=c.key,
                            ref=d["ref"],
                            start=s.start,
                            text=s.text,
                            doc=s.document,
                            active=(c.key, s.start, s.end) in active,
                            reason=check.reason,
                            score=c.score,
                        )
                    )
    return rows


def baseline(rows):
    ref = json.loads((DATA / "exam_evidence658.json").read_bytes())["658"]["stats"]
    for y, expected in ref.items():
        group = [r for r in rows if str(r["year"]) == y]
        options = [o for r in group for o in r["options"]]
        reasons = Counter("reason_" + o["reason"] for o in options)
        if (
            len(group) != expected["total"]
            or sum(o["active"] for o in options) != expected["eligible"]
            or reasons != {k: v for k, v in expected.items() if k.startswith("reason_")}
        ):
            raise ValueError("658 replay drift")
    return dict(Counter(o["reason"] for r in rows for o in r["options"]))


def prepare(root):
    private(root)
    rows = build(root)
    print(baseline(rows), digest(rows))
    with (root / "shortlist708.json").open("x") as f:
        json.dump(rows, f, ensure_ascii=False)


PIN = "2b2bc6ea2db3dd90961648a44c0e7d6096cee3bedb990ef7500d26d8053d945b"


def rows(root):
    private(root)
    data = json.loads((root / "shortlist708.json").read_bytes())
    if digest(data) != PIN or len(data) != 243:
        raise ValueError("unbound shortlist")
    return data


# Current checkpoint
STAGE = 659


def measure(root):
    return baseline(rows(root))


if __name__ == "__main__":
    import sys

    path = Path(sys.argv[1]).resolve()
    if not (path / "shortlist708.json").exists():
        prepare(path)
    print(json.dumps(measure(path), sort_keys=True))
