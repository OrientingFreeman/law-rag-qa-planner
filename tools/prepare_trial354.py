"""349. Pin one external national grade-7 paper and export only answer-free rows."""

import argparse
from hashlib import sha256
from pathlib import Path

from .prepare_reasoning import SPLIT, extract
from .prepare_rebuttal import common, remove_heading
from .run_span348 import core, base, digest, persist, private

YEAR = 2014
DAY = "2014-07-26"
PAGE = "f115fa520cdd0034f343572457392cd90d0717b549404f84d10b8adf1c580472"
ROWS = "2fd33966f6be03390ca838ebdc1037d5214c4577b6e0ac51e8af9369931a858e"


def paper(raw):
    split = core.read(SPLIT)
    if (
        str(YEAR) in split["papers"]
        or str(YEAR) in split["controls"]
        or PAGE in split["controls"].values()
        or sha256(raw).hexdigest() != PAGE
    ):
        raise ValueError("different or previously registered paper")
    return checked(extract(raw, 20))


def checked(rows):
    if len(rows) != 20 or digest(rows) != ROWS:
        raise ValueError("changed paper")
    return rows


def requests(rows, day):
    """Projection metadata remains local. Only the dated query goes into inference."""
    unique = set()
    for row in rows:
        layout = base.layout_for(row)
        if not layout.labels or len(set(layout.labels)) != len(layout.labels):
            raise ValueError("missing assertion boundary")
        group = []
        for label, raw in zip(layout.labels, layout.claims, strict=True):
            data = dict(
                day=day, context=common(row[0]), claim=remove_heading(raw, layout)
            )
            q = base.isolated(row[0], layout, data)
            key = digest([row[0], label, raw])
            if not q.text.strip() or key in unique:
                raise ValueError("empty or repeated claim")
            unique.add(key)
            group.append((label, key, q))
        yield base.assignment(row[0], layout)[0], group


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    private(args.out)
    rows = paper(args.source.read_bytes())
    persist(args.out / "paper", rows)
    print(len(rows), sum(len(g) for _, g in requests(rows, DAY)))
