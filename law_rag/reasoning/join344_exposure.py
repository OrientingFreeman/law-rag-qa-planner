"""339. Offline, label-free comparison of two inventoried batches. Never certifies novelty."""

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
from .exam_live import digest
from .link334_search import grams
from .syntax322_korean import compact


def entries(batch):
    if set(batch) != {"source", "day", "role", "claims"} or batch["role"] not in (
        "development",
        "candidate",
    ):
        raise ValueError("need unsealed inventory")
    date.fromisoformat(batch["day"])
    if (
        not batch["source"].strip()
        or not batch["claims"]
        or not isinstance(batch["claims"], list)
    ):
        raise ValueError("empty inventory")
    for c in batch["claims"]:
        if (
            set(c) != {"text", "families", "cases", "exposed"}
            or type(c["exposed"]) is not bool
        ):
            raise ValueError("expected label-free exposure record")
        for k in ("families", "cases"):
            if not isinstance(c[k], list) or any(
                not isinstance(v, str) or not compact(v) for v in c[k]
            ):
                raise ValueError("invalid group")
        text = re.sub("[^가-힣A-Za-z0-9]", "", compact(c["text"]))
        if not text:
            raise ValueError("no text")
        yield text, grams(text), set(map(compact, c["families"])), set(
            map(compact, c["cases"])
        ), c["exposed"]


def audit(history, candidate):
    """Count each candidate at most once per risk. Unknown provenance stays visible."""
    if history["role"] != "development":
        raise ValueError("expected development comparison")
    base = list(entries(history))
    counts = Counter()
    seen = []
    for text, words, families, cases, exposed in entries(candidate):
        flags = set()
        if (
            exposed
            or candidate["role"] == "development"
            or candidate["source"].strip() == history["source"].strip()
        ):
            flags.add("exposed")
        if not families or not words:
            flags.add("incomplete")
        if not cases:
            flags.add("no_case_id")
        for raw, terms, groups, ids, _ in base:
            if raw == text:
                flags.add("exact")
            elif words and 5 * len(words & terms) >= 4 * len(words | terms):
                flags.add("near")
            if families & groups:
                flags.add("family")
            if cases & ids:
                flags.add("case")
        if text in seen:
            flags.add("duplicate")
        seen.append(text)
        counts.update(sorted(flags))
    return dict(
        history=digest(history),
        batch=digest(candidate),
        total=len(seen),
        counts=counts,
        disposition="development" if counts["exposed"] else "review_required",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("history", "candidate"):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    print(
        json.dumps(
            audit(
                *(
                    json.loads(p.read_text(encoding="utf8"))
                    for p in (a.history, a.candidate)
                )
            ),
            sort_keys=True,
        )
    )
