"""Post-hoc analysis only. Never use model-only fills as legal proofs."""

import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import sys

from law_rag.reasoning.exam_nli_model import KoreanNLI
from .score_direct_exam import counts, score_sheet
from .structured_exam_probe import frames, sample, digest
from .score_structured_exam import judge, diagnose, invert


def run(root, court, nli):
    _, packets, cases = sample(root, court)
    pairs = frames(root, cases)
    core = {k: cases[k] for k in pairs}
    model = KoreanNLI(nli)

    def nli_answer(c, law):
        pred = model.predict([(law.render(), c.render())])[0]
        return {
            "entailment": True,
            "contradiction": False,
            "neutral": None,
            "length": None,
        }[pred.get("hold") or pred["label"]]

    logic = {}
    answers = {}
    gaps = {}
    probes = {name: Counter() for name in ("missing", "opposite", "other_law")}

    def record(name, c, law):
        value = nli_answer(c, law)
        probes[name][{None: "hold", True: "positive", False: "negative"}[value]] += 1

    ordered = sorted(pairs)
    for i, k in enumerate(ordered):
        c, law = pairs[k]
        logic[k] = judge(c, [law])
        answers[k] = nli_answer(c, law)
        gaps[k] = diagnose(c, law)
        # Rotate within the same year. Similarity and absence of overlap are not guaranteed.
        alt = next(
            j for j in ordered[i + 1 :] + ordered[:i] if core[j][0] == core[k][0]
        )
        record("other_law", c, pairs[alt][1])
        if logic[k] is not None:
            for atom in law.guards:
                rest = tuple(x for x in c.guards if x != atom)
                record("missing", replace(c, guards=rest), law)
                record("opposite", replace(c, guards=rest + (invert(atom),)), law)

    joined = {k: answers[k] if logic[k] is None else logic[k] for k in pairs}
    seal = digest([logic, answers, joined, gaps, probes])
    print("post-hoc prediction digest", seal, file=sys.stderr, flush=True)
    labels = score_sheet(root, packets, core)

    def subgroup(keys):
        return counts({k: labels[k] for k in keys}, {k: answers[k] for k in keys})

    return dict(
        seal=seal,
        logic=counts(labels, logic),
        klue=counts(labels, answers),
        hypothetical=counts(labels, joined),
        klue_by_gap={
            g: subgroup([k for k in pairs if gaps[k] == g])
            for g in sorted(set(gaps.values()))
        },
        klue_on_holds=subgroup([k for k in pairs if logic[k] is None]),
        controls=probes,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "court", "nli"):
        p.add_argument(arg, type=Path)
    print(json.dumps(run(**vars(p.parse_args())), indent=2, sort_keys=True))
