"""Reproduce the prior stress population and report exact same-item changes."""

from collections import Counter
from pathlib import Path
import argparse
from .probe_readiness import probe
from .run_readiness import read, save, digest, DATA
from law_rag.reasoning.exam_scoped_semantics import relation
from law_rag.reasoning.exam_transfer_probe import changes, assess, summarize
from law_rag.reasoning.exam_nli_audit import examples, YES, NO


def compare(rows):
    baseline = Counter()
    current = Counter()
    transitions = Counter()
    for row in rows:
        source = row["source"]
        for v in changes(source):
            old = assess(source, v.text).value
            new = relation(source, v.text)
            for counter, result in ((baseline, old), (current, new)):
                tag = {None: "abstained", True: "retained", False: "reversed"}[result]
                counter[v.kind, v.expectation, tag] += 1
            if old != new:
                transitions[f"{v.kind}:{old}->{new}"] += 1
    return dict(
        sample=digest(rows),
        n=len(rows),
        prior=summarize(baseline),
        current=summarize(current),
        transitions=transitions,
    )


def benchmark():
    totals = {}
    for name, method in (("prior", lambda a, b: assess(a, b).value), ("current", relation)):
        c = Counter()
        for _, pair, label in examples():
            expected = {YES: True, NO: False}.get(label)
            value = method(*pair)
            c["n"] += 1
            c["exact"] += value == expected
            c["answered"] += value is not None
            c["unsupported"] += value is not None and expected is None
            c["wrong_sign"] += value is not None and expected is not None and value != expected
        totals[name] = c
    return totals


def run(folder, baseline):
    r = compare(probe(folder, baseline, True))
    prev = read(DATA / "exam_readiness_probe.json")
    if r["n"] != prev["dockets"] or r["prior"] != prev["variants"]:
        raise ValueError("stress controls changed")
    return dict(r, contrast=benchmark(), role="source_derived_development", independent_labels=0)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("folder", "baseline", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    r = run(a.folder, a.baseline)
    f = a.out / "stress"
    if f.exists():
        if digest(read(f)) != digest(r):
            raise ValueError("different transfer check")
    else:
        save(f, r)
    print(r["transitions"], r["contrast"])
