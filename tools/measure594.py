"""Sentence transformations are distinct from exam scoring."""

import argparse
from collections import Counter
from pathlib import Path
import re
from law_rag.reasoning.auto594 import Reader, compact
from .measure588 import Query, digest, measure, save


def controls(reader):
    stats = Counter()
    pool = sorted(
        (digest([r.key, r.start]), r)
        for rr in reader.rules.values()
        for r in rr
        if re.search(r"(?:할수있다|할수없다|하여야한다)$", compact(r.text))
    )
    for _, r in pool[:64]:
        s = compact(r.text)

        def decide(v):
            return reader.decide(Query(v, r.day))[0]["state"]

        stats["sample"] += 1
        stats["original_true"] += decide(s) == "TRUE"
        stats["restated_true"] += decide(s + "고 볼 것이다.") == "TRUE"
        changed = re.sub(
            r"(?:할수있다|할수없다|하여야한다)$",
            lambda m: "하여야한다" if m[0].startswith("할") else "할수있다",
            s,
        )
        stats["different_mode_held"] += decide(changed) == "UNKNOWN"
        if s.endswith(("할수없다", "할수있다")):
            state = decide(s[:-2] + ("없다" if s.endswith("있다") else "있다"))
            stats["reverse_" + state] += 1
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    save(measure(p.parse_args().root, Reader, controls=controls))
