"""Re-run the original 250 perturbations and freeze predictions without their targets."""

from collections import Counter, defaultdict
from law_rag.reasoning.reuse_probes import probes, variants, readings
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.meaning_frame import parse, compare
from law_rag.reasoning.semantics256_alignment import align
from law_rag.reasoning.exam_entailment import LABELS
from law_rag.reasoning.passage_query import query
from .pairs_semantics256 import FILES, REVISION


def matrix(data, klue):
    if klue["model"] != REVISION or klue["files"] != FILES or klue["labels"].keys() != data.keys():
        raise ValueError("unregistered model or cohort")
    predictions = {}
    for key, (_, _, _, premise, assertion, _) in data.items():
        baseline = compare(parse(premise), parse(assertion))
        model = klue["labels"][key]
        if digest([premise, assertion]) != key or model not in LABELS:
            raise ValueError("detached prediction or truncated input")
        predictions[key] = dict(
            atom={True: "entailment", False: "contradiction", None: "neutral"}[baseline],
            klue=model,
            structured=align(premise, assertion).relation,
        )
    return predictions


def grounding(paths):
    return sorted((p["method"].removeprefix("semantic_"), digest(p["trace"])) for p in paths)


def regression(reviewer, seeds, expected):
    if digest(probes(reviewer.case, seeds)) != digest(expected):
        raise ValueError("250 seeds, transformations or evidence changed")
    counts = defaultdict(Counter)
    history = []
    for raw, keys, old in seeds:
        # A single relation can have several independent dated authorities.
        # Compare all of them, independent of path order and assertion hash.
        originals, _ = reviewer.case.review(query(raw), keys)
        sources = grounding(originals)
        seen = set()
        for kind, text, want in variants(raw, old):
            if text in seen or text == readings(raw):
                continue
            seen.add(text)
            paths, state = reviewer.review(text, keys=keys)
            got = paths[0]["truth"] if paths else None
            if paths and grounding(paths) != sources:
                raise ValueError("changed grounding")
            counts[kind]["pass" if got is want else "abstain" if got is None else "unexpected"] += 1
            history.append((digest(text), want, state, digest(paths)))
    if len(history) != expected["pairs"]:
        raise ValueError("missing perturbations")
    return dict(seeds=len(seeds), pairs=len(history), by_kind=dict(counts), trace=digest(history))
